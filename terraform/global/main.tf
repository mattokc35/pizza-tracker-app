# "Global" layer — singleton infrastructure shared by all 3 environments:
# the VPC/network, the one shared RDS instance (with all 3 logical
# databases), the ECR repos, the ECS cluster, the shared ALB, and the
# GitHub OIDC deploy role. Applied independently from
# terraform/environments (which creates the per-environment ECS
# services/CloudFront distributions/photo buckets).
#
# State: s3://<state bucket>/global/terraform.tfstate (see backend.tf).

terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {
    # Bucket/table/region/key supplied via -backend-config=backend.hcl
    # (see backend.hcl.example) — kept out of this file so the same code
    # works regardless of which bootstrap state bucket name was chosen.
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = local.common_tags
  }
}

locals {
  common_tags = {
    Project   = var.project
    ManagedBy = "terraform"
    Layer     = "global"
  }
}

module "network" {
  source     = "../modules/network"
  project    = var.project
  aws_region = var.aws_region
  tags       = local.common_tags
}

module "ecs_cluster" {
  source  = "../modules/ecs_cluster"
  project = var.project
  tags    = local.common_tags
}

module "ecr" {
  source  = "../modules/ecr"
  project = var.project
  tags    = local.common_tags
}

module "alb" {
  source                    = "../modules/alb"
  project                   = var.project
  vpc_id                    = module.network.vpc_id
  public_subnet_ids         = module.network.public_subnet_ids
  fargate_security_group_id = module.network.fargate_tasks_security_group_id
  tags                      = local.common_tags
}

module "rds" {
  source                    = "../modules/rds"
  project                   = var.project
  aws_region                = var.aws_region
  private_subnet_ids        = module.network.private_subnet_ids
  rds_security_group_id     = module.network.rds_security_group_id
  fargate_subnet_ids        = module.network.public_subnet_ids
  fargate_security_group_id = module.network.fargate_tasks_security_group_id
  ecs_cluster_arn           = module.ecs_cluster.cluster_arn
  tags                      = local.common_tags
}

module "oidc_iam" {
  source            = "../modules/oidc_iam"
  project           = var.project
  github_repo       = var.github_repo
  state_bucket_name = var.state_bucket_name
  lock_table_name   = var.lock_table_name
  tags              = local.common_tags
}
