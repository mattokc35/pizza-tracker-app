# Per-environment layer (dev/staging/prod) — same codebase, selected via
# `-var-file=envs/<environment>.tfvars` at init/plan/apply time. Reads
# the shared "global" layer's resources (VPC, RDS, ECR, ECS cluster, ALB)
# via remote state rather than duplicating them.
#
# State: s3://<state bucket>/env/<environment>/terraform.tfstate (see
# backend.hcl.example — the per-env key is supplied at `terraform init`
# time, not hardcoded here, so one codebase drives all 3 environments'
# independent state files).

terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {}
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = local.common_tags
  }
}

locals {
  common_tags = {
    Project     = var.project
    ManagedBy   = "terraform"
    Environment = var.environment
  }
}

data "terraform_remote_state" "global" {
  backend = "s3"
  config = {
    bucket = var.state_bucket_name
    key    = "global/terraform.tfstate"
    # NOTE: this is the region the *state bucket* lives in
    # (var.state_bucket_region), not var.aws_region (where this
    # environment's infrastructure is deployed) — the two can differ.
    region         = var.state_bucket_region
    dynamodb_table = var.lock_table_name
  }
}

module "photos" {
  source      = "../modules/s3_cloudfront"
  project     = var.project
  environment = var.environment
  tags        = local.common_tags
}

module "cloudfront_app" {
  source        = "../modules/cloudfront_app"
  project       = var.project
  environment   = var.environment
  alb_dns_name  = data.terraform_remote_state.global.outputs.alb_dns_name
  frontend_port = var.frontend_port
  backend_port  = var.backend_port
  tags          = local.common_tags
}

module "ecs_service" {
  source  = "../modules/ecs_service"
  project = var.project

  environment       = var.environment
  aws_region        = var.aws_region
  vpc_id            = data.terraform_remote_state.global.outputs.vpc_id
  subnet_ids        = data.terraform_remote_state.global.outputs.public_subnet_ids
  security_group_id = data.terraform_remote_state.global.outputs.fargate_tasks_security_group_id
  cluster_arn       = data.terraform_remote_state.global.outputs.ecs_cluster_arn
  alb_arn           = data.terraform_remote_state.global.outputs.alb_arn
  frontend_port     = var.frontend_port
  backend_port      = var.backend_port
  desired_count     = var.desired_count

  backend_image  = "${data.terraform_remote_state.global.outputs.backend_ecr_repository_url}:${var.image_tag}"
  frontend_image = "${data.terraform_remote_state.global.outputs.frontend_ecr_repository_url}:${var.image_tag}"

  db_secret_arn   = data.terraform_remote_state.global.outputs.rds_env_secret_arns[var.environment]
  app_secrets_arn = var.app_secrets_arn

  photos_bucket_name       = module.photos.bucket_name
  photos_bucket_arn        = module.photos.bucket_arn
  photos_cloudfront_domain = module.photos.cloudfront_domain

  auth_stub_mode         = var.auth_stub_mode
  auth0_domain           = var.auth0_domain
  auth0_client_id        = var.auth0_client_id
  auth0_audience         = var.auth0_audience
  geocoding_provider     = var.geocoding_provider
  ai_tagging_provider    = var.ai_tagging_provider
  concierge_llm_provider = var.concierge_llm_provider

  backend_public_url  = "https://${module.cloudfront_app.backend_domain_name}"
  frontend_public_url = "https://${module.cloudfront_app.frontend_domain_name}"

  tags = local.common_tags
}
