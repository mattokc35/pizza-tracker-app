# RDS module (shared across all 3 environments).
#
# One db.t4g.micro Postgres+PostGIS instance in the private subnets (no
# internet access needed or allowed). Logical per-environment databases
# and least-privilege roles are *not* created via Terraform's postgresql
# provider — the GitHub Actions runner applying this config has no network
# path into the VPC (there's no NAT Gateway and RDS is intentionally
# private), so Terraform itself can never open a direct TCP connection to
# the instance. Instead, database/role bootstrapping runs inside a
# one-off Fargate task (`db-init`), which *does* run inside the VPC and
# can reach RDS over the fargate_tasks -> rds security group rule from the
# network module. See scripts/bootstrap-db.sh.

terraform {
  required_version = ">= 1.6"
}

resource "random_password" "master" {
  length  = 32
  special = false
}

resource "aws_db_subnet_group" "main" {
  name       = "${var.project}-db-subnets"
  subnet_ids = var.private_subnet_ids

  tags = var.tags
}

resource "aws_db_instance" "main" {
  identifier     = "${var.project}-db"
  engine         = "postgres"
  engine_version = "16"
  instance_class = var.instance_class

  allocated_storage     = 20
  max_allocated_storage = 50
  storage_type          = "gp3"
  storage_encrypted     = true

  db_name  = "postgres"
  username = "pizza_admin"
  password = random_password.master.result

  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [var.rds_security_group_id]
  publicly_accessible    = false
  multi_az               = false

  backup_retention_period   = var.backup_retention_period
  skip_final_snapshot       = false
  final_snapshot_identifier = "${var.project}-db-final"

  deletion_protection = var.deletion_protection

  tags = var.tags
}

resource "aws_secretsmanager_secret" "master" {
  name = "${var.project}/rds/master"
  tags = var.tags
}

resource "aws_secretsmanager_secret_version" "master" {
  secret_id = aws_secretsmanager_secret.master.id
  secret_string = jsonencode({
    host     = aws_db_instance.main.address
    port     = aws_db_instance.main.port
    username = aws_db_instance.main.username
    password = random_password.master.result
  })
}

# ---------------------------------------------------------------------
# Per-environment logical database + least-privilege role
# ---------------------------------------------------------------------

resource "random_password" "env" {
  for_each = var.environments
  length   = 32
  special  = false
}

resource "aws_secretsmanager_secret" "env_db" {
  for_each = var.environments
  name     = "${var.project}/${each.key}/rds-app-user"
  tags     = var.tags
}

resource "aws_secretsmanager_secret_version" "env_db" {
  for_each  = var.environments
  secret_id = aws_secretsmanager_secret.env_db[each.key].id
  secret_string = jsonencode({
    host         = aws_db_instance.main.address
    port         = aws_db_instance.main.port
    database     = each.value.db_name
    username     = "${each.key}_app"
    password     = random_password.env[each.key].result
    database_url = "postgresql+psycopg2://${each.key}_app:${random_password.env[each.key].result}@${aws_db_instance.main.address}:${aws_db_instance.main.port}/${each.value.db_name}"
  })
}

# ---------------------------------------------------------------------
# db-init: one-off Fargate task definition that runs scripts/bootstrap-db.sh
# ---------------------------------------------------------------------

resource "aws_iam_role" "db_init_execution" {
  name = "${var.project}-db-init-execution"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "ecs-tasks.amazonaws.com" }
    }]
  })

  tags = var.tags
}

resource "aws_iam_role_policy_attachment" "db_init_execution" {
  role       = aws_iam_role.db_init_execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_cloudwatch_log_group" "db_init" {
  name              = "/ecs/${var.project}-db-init"
  retention_in_days = 14
  tags              = var.tags
}

resource "aws_ecs_task_definition" "db_init" {
  family                   = "${var.project}-db-init"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "256"
  memory                   = "512"
  execution_role_arn       = aws_iam_role.db_init_execution.arn

  container_definitions = jsonencode([
    {
      name      = "db-init"
      image     = "postgres:16-alpine"
      essential = true
      command   = ["sh", "-c", file("${path.module}/scripts/bootstrap-db.sh")]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.db_init.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "db-init"
        }
      }
    }
  ])

  tags = var.tags
}

# One run-task invocation per environment, re-triggered whenever the
# bootstrap script or that environment's generated password changes.
resource "null_resource" "db_init" {
  for_each = var.environments

  triggers = {
    script_hash = filesha256("${path.module}/scripts/bootstrap-db.sh")
    password    = random_password.env[each.key].result
    db_instance = aws_db_instance.main.id
  }

  provisioner "local-exec" {
    command = <<-EOT
      set -eu
      TASK_ARN=$(aws ecs run-task \
        --region ${var.aws_region} \
        --cluster ${var.ecs_cluster_arn} \
        --task-definition ${aws_ecs_task_definition.db_init.arn} \
        --launch-type FARGATE \
        --network-configuration "awsvpcConfiguration={subnets=[${join(",", var.fargate_subnet_ids)}],securityGroups=[${var.fargate_security_group_id}],assignPublicIp=ENABLED}" \
        --overrides '{"containerOverrides":[{"name":"db-init","environment":[
          {"name":"PGHOST","value":"${aws_db_instance.main.address}"},
          {"name":"PGPORT","value":"${aws_db_instance.main.port}"},
          {"name":"PGUSER","value":"${aws_db_instance.main.username}"},
          {"name":"PGPASSWORD","value":"${random_password.master.result}"},
          {"name":"NEW_DB_NAME","value":"${each.value.db_name}"},
          {"name":"NEW_DB_USER","value":"${each.key}_app"},
          {"name":"NEW_DB_PASSWORD","value":"${random_password.env[each.key].result}"}
        ]}]}' \
        --query 'tasks[0].taskArn' --output text)
      echo "Launched db-init task $TASK_ARN for environment ${each.key}"
      aws ecs wait tasks-stopped --region ${var.aws_region} --cluster ${var.ecs_cluster_arn} --tasks "$TASK_ARN"
      EXIT_CODE=$(aws ecs describe-tasks --region ${var.aws_region} --cluster ${var.ecs_cluster_arn} --tasks "$TASK_ARN" \
        --query 'tasks[0].containers[0].exitCode' --output text)
      if [ "$EXIT_CODE" != "0" ]; then
        echo "db-init task for ${each.key} failed with exit code $EXIT_CODE" >&2
        exit 1
      fi
    EOT
  }

  depends_on = [aws_db_instance.main]
}
