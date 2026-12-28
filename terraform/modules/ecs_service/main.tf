# Per-environment ECS Fargate services: frontend (Next.js) + backend
# (FastAPI + Redis sidecar for Celery broker/cache). One instance of this
# module is applied per environment (dev/staging/prod) from
# terraform/environments.
#
# Exposed to the world via the shared ALB (modules/alb) on 2 dedicated
# listener ports (frontend_port, backend_port) — see modules/cloudfront_app
# for the per-env CloudFront distributions that sit in front of those
# listeners and give each environment a stable HTTPS *.cloudfront.net URL.

terraform {
  required_version = ">= 1.6"
}

locals {
  name = "${var.project}-${var.environment}"
}

# ---------------------------------------------------------------------
# IAM
# ---------------------------------------------------------------------

resource "aws_iam_role" "execution" {
  name = "${local.name}-execution"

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

resource "aws_iam_role_policy_attachment" "execution_managed" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

# Execution role needs to read the Secrets Manager secrets referenced in
# the task definition (DB creds, Auth0/OpenAI/Google Maps keys).
resource "aws_iam_role_policy" "execution_secrets" {
  name = "${local.name}-execution-secrets"
  role = aws_iam_role.execution.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = compact([var.db_secret_arn, var.app_secrets_arn])
    }]
  })
}

resource "aws_iam_role" "backend_task" {
  name = "${local.name}-backend-task"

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

# The backend talks to S3 directly via this task role (no static AWS
# access keys anywhere) when STORAGE_PROVIDER=s3.
resource "aws_iam_role_policy" "backend_task_s3" {
  name = "${local.name}-backend-s3"
  role = aws_iam_role.backend_task.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = [
        "s3:PutObject",
        "s3:GetObject",
        "s3:DeleteObject",
      ]
      Resource = "${var.photos_bucket_arn}/*"
    }]
  })
}

# ---------------------------------------------------------------------
# Logs
# ---------------------------------------------------------------------

resource "aws_cloudwatch_log_group" "backend" {
  name              = "/ecs/${local.name}-backend"
  retention_in_days = 14
  tags              = var.tags
}

resource "aws_cloudwatch_log_group" "frontend" {
  name              = "/ecs/${local.name}-frontend"
  retention_in_days = 14
  tags              = var.tags
}

# ---------------------------------------------------------------------
# Target groups + listeners on the shared ALB
# ---------------------------------------------------------------------

resource "aws_lb_target_group" "frontend" {
  name        = "${local.name}-fe"
  port        = 3000
  protocol    = "HTTP"
  vpc_id      = var.vpc_id
  target_type = "ip"

  health_check {
    path                = "/"
    healthy_threshold   = 2
    unhealthy_threshold = 5
    interval            = 30
    timeout             = 10
  }

  tags = var.tags

  # Without this, Terraform's default destroy-then-create replace order
  # tries to delete this target group while aws_lb_listener.frontend's
  # default_action still points at it, failing with
  # "ResourceInUse: Target group ... is currently in use by a listener
  # or a rule". create_before_destroy makes Terraform create the
  # replacement, repoint the listener at it, and only then destroy the
  # old one — the same fix prevents any accidental destroy of a target
  # group that's still actually live/attached.
  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_lb_target_group" "backend" {
  name        = "${local.name}-be"
  port        = 8000
  protocol    = "HTTP"
  vpc_id      = var.vpc_id
  target_type = "ip"

  health_check {
    path                = "/health"
    healthy_threshold   = 2
    unhealthy_threshold = 5
    interval            = 30
    timeout             = 10
  }

  tags = var.tags

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_lb_listener" "frontend" {
  load_balancer_arn = var.alb_arn
  port              = var.frontend_port
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.frontend.arn
  }
}

resource "aws_lb_listener" "backend" {
  load_balancer_arn = var.alb_arn
  port              = var.backend_port
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.backend.arn
  }
}

# ---------------------------------------------------------------------
# Backend task (FastAPI + Redis sidecar for Celery broker/cache)
# ---------------------------------------------------------------------

resource "aws_ecs_task_definition" "backend" {
  family                   = "${local.name}-backend"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.backend_cpu
  memory                   = var.backend_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.backend_task.arn

  container_definitions = jsonencode([
    {
      name         = "backend"
      image        = var.backend_image
      essential    = true
      portMappings = [{ containerPort = 8000, protocol = "tcp" }]
      environment = concat([
        { name = "ENVIRONMENT", value = var.environment },
        { name = "CELERY_BROKER_URL", value = "redis://localhost:6379/0" },
        { name = "CELERY_RESULT_BACKEND", value = "redis://localhost:6379/0" },
        { name = "CACHE_PROVIDER", value = "redis" },
        { name = "STORAGE_PROVIDER", value = "s3" },
        { name = "AWS_S3_BUCKET", value = var.photos_bucket_name },
        { name = "AWS_REGION", value = var.aws_region },
        { name = "CLOUDFRONT_DOMAIN", value = var.photos_cloudfront_domain },
        { name = "AUTH_STUB_MODE", value = tostring(var.auth_stub_mode) },
        { name = "AUTH0_DOMAIN", value = var.auth0_domain },
        { name = "AUTH0_CLIENT_ID", value = var.auth0_client_id },
        { name = "AUTH0_AUDIENCE", value = var.auth0_audience },
        { name = "GEOCODING_PROVIDER", value = var.geocoding_provider },
        { name = "AI_TAGGING_PROVIDER", value = var.ai_tagging_provider },
        { name = "CONCIERGE_LLM_PROVIDER", value = var.concierge_llm_provider },
        { name = "SENTRY_ENVIRONMENT", value = var.environment },
        { name = "LOG_FORMAT", value = "json" },
      ], var.extra_backend_environment)
      secrets = concat(
        [{ name = "DATABASE_URL", valueFrom = "${var.db_secret_arn}:database_url::" }],
        var.app_secrets_arn != "" ? [
          { name = "AUTH0_CLIENT_SECRET", valueFrom = "${var.app_secrets_arn}:auth0_client_secret::" },
          { name = "GOOGLE_MAPS_API_KEY", valueFrom = "${var.app_secrets_arn}:google_maps_api_key::" },
          { name = "OPENAI_API_KEY", valueFrom = "${var.app_secrets_arn}:openai_api_key::" },
          { name = "SENTRY_DSN", valueFrom = "${var.app_secrets_arn}:sentry_dsn::" },
          # Only consumed by the one-time scripts/import_places_backfill.py
          # job (run via a one-off `aws ecs run-task` against this same
          # task definition, see docs/PLACES_IMPORT.md) -- not read by the
          # normal backend app process, but wiring it here means the
          # import job reuses this task def/secret instead of a bespoke one.
          { name = "GOOGLE_PLACES_API_KEY", valueFrom = "${var.app_secrets_arn}:google_places_api_key::" },
        ] : []
      )
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.backend.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "backend"
        }
      }
    },
    {
      name      = "redis"
      image     = "redis:7-alpine"
      essential = true
      # No persistent volume on purpose — Celery broker/result backend
      # and the recommendation similarity cache are both fine to lose on
      # restart/scale-to-zero (see Phase 8 plan risk notes).
      portMappings = [{ containerPort = 6379, protocol = "tcp" }]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.backend.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "redis"
        }
      }
    }
  ])

  tags = var.tags
}

resource "aws_ecs_service" "backend" {
  name            = "${local.name}-backend"
  cluster         = var.cluster_arn
  task_definition = aws_ecs_task_definition.backend.arn
  desired_count   = var.desired_count
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = var.subnet_ids
    security_groups  = [var.security_group_id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.backend.arn
    container_name   = "backend"
    container_port   = 8000
  }

  # Scale-to-zero (dev/staging) means Terraform shouldn't fight manual/
  # workflow_dispatch desired_count changes between applies.
  lifecycle {
    ignore_changes = [desired_count]
  }

  depends_on = [aws_lb_listener.backend]

  tags = var.tags
}

# ---------------------------------------------------------------------
# Frontend task (Next.js)
# ---------------------------------------------------------------------

resource "aws_ecs_task_definition" "frontend" {
  family                   = "${local.name}-frontend"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.frontend_cpu
  memory                   = var.frontend_memory
  execution_role_arn       = aws_iam_role.execution.arn

  container_definitions = jsonencode([
    {
      name         = "frontend"
      image        = var.frontend_image
      essential    = true
      portMappings = [{ containerPort = 3000, protocol = "tcp" }]
      environment = concat([
        # NOTE: this is a *runtime* container env var, but
        # `NEXT_PUBLIC_*` vars are inlined into the browser bundle at
        # Next.js *build* time (see the Docker build-arg of the same
        # name in frontend/Dockerfile.prod / .github/workflows/deploy.yml,
        # which is what the browser actually uses). This entry is kept so
        # the name matches that build-time value for anyone inspecting
        # the running task, and in case any server-only code reads it
        # directly at runtime, but it does not affect the already-built
        # client bundle.
        { name = "NEXT_PUBLIC_API_BASE_URL", value = var.backend_public_url },
        { name = "API_URL", value = var.backend_public_url },
        { name = "NEXT_PUBLIC_AUTH_STUB_MODE", value = tostring(var.auth_stub_mode) },
        { name = "APP_BASE_URL", value = var.frontend_public_url },
        { name = "AUTH0_DOMAIN", value = var.auth0_domain },
        { name = "AUTH0_CLIENT_ID", value = var.auth0_client_id },
      ], var.extra_frontend_environment)
      secrets = var.app_secrets_arn != "" ? [
        { name = "AUTH0_CLIENT_SECRET", valueFrom = "${var.app_secrets_arn}:auth0_client_secret::" },
        { name = "AUTH0_SECRET", valueFrom = "${var.app_secrets_arn}:auth0_session_secret::" },
      ] : []
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.frontend.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "frontend"
        }
      }
    }
  ])

  tags = var.tags
}

resource "aws_ecs_service" "frontend" {
  name            = "${local.name}-frontend"
  cluster         = var.cluster_arn
  task_definition = aws_ecs_task_definition.frontend.arn
  desired_count   = var.desired_count
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = var.subnet_ids
    security_groups  = [var.security_group_id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.frontend.arn
    container_name   = "frontend"
    container_port   = 3000
  }

  lifecycle {
    ignore_changes = [desired_count]
  }

  depends_on = [aws_lb_listener.frontend]

  tags = var.tags
}
