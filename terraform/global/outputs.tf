output "vpc_id" {
  value = module.network.vpc_id
}

output "public_subnet_ids" {
  value = module.network.public_subnet_ids
}

output "fargate_tasks_security_group_id" {
  value = module.network.fargate_tasks_security_group_id
}

output "ecs_cluster_arn" {
  value = module.ecs_cluster.cluster_arn
}

output "alb_arn" {
  value = module.alb.arn
}

output "alb_dns_name" {
  value = module.alb.dns_name
}

output "backend_ecr_repository_url" {
  value = module.ecr.backend_repository_url
}

output "frontend_ecr_repository_url" {
  value = module.ecr.frontend_repository_url
}

output "backend_ecr_repository_name" {
  value = module.ecr.backend_repository_name
}

output "frontend_ecr_repository_name" {
  value = module.ecr.frontend_repository_name
}

output "rds_env_secret_arns" {
  value = module.rds.env_secret_arns
}

output "github_deploy_role_arn" {
  value = module.oidc_iam.deploy_role_arn
}
