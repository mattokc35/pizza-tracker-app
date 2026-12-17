# ECS cluster module — one Fargate cluster shared by all 3 environments'
# services (dev/staging/prod), each created independently by the
# ecs_service module in terraform/environments.

terraform {
  required_version = ">= 1.6"
}

resource "aws_ecs_cluster" "main" {
  name = "${var.project}-cluster"

  setting {
    name  = "containerInsights"
    value = "disabled" # keep cost down; enable later if observability needs grow
  }

  tags = var.tags
}
