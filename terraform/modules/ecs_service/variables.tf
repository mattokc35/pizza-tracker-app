variable "project" {
  type    = string
  default = "pizza-tracker"
}

variable "environment" {
  description = "dev | staging | prod"
  type        = string
}

variable "aws_region" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
}

variable "security_group_id" {
  type = string
}

variable "cluster_arn" {
  type = string
}

variable "alb_arn" {
  type = string
}

variable "frontend_port" {
  description = "Dedicated ALB listener port for this environment's frontend."
  type        = number
}

variable "backend_port" {
  description = "Dedicated ALB listener port for this environment's backend."
  type        = number
}

variable "desired_count" {
  description = "Initial task count. Scale-to-zero envs (dev/staging) should start at 0; prod should be >= 1. Changed afterwards via the scale-env workflow, not Terraform (see lifecycle.ignore_changes)."
  type        = number
  default     = 1
}

variable "backend_image" {
  type = string
}

variable "frontend_image" {
  type = string
}

variable "backend_cpu" {
  type    = string
  default = "512"
}

variable "backend_memory" {
  type    = string
  default = "1024"
}

variable "frontend_cpu" {
  type    = string
  default = "256"
}

variable "frontend_memory" {
  type    = string
  default = "512"
}

variable "db_secret_arn" {
  description = "Secrets Manager ARN holding this environment's DATABASE_URL (see modules/rds env_secret_arns output)."
  type        = string
}

variable "app_secrets_arn" {
  description = "Secrets Manager ARN holding this environment's Auth0/OpenAI/Google Maps/Sentry secrets, created manually by the user once real credentials exist (see docs/AUTH0_SETUP.md). Empty string = not yet configured; the corresponding secrets blocks are omitted and every integration stays in stub mode."
  type        = string
  default     = ""
}

variable "photos_bucket_name" {
  type = string
}

variable "photos_bucket_arn" {
  type = string
}

variable "photos_cloudfront_domain" {
  type = string
}

variable "auth_stub_mode" {
  type    = bool
  default = true
}

variable "auth0_domain" {
  type    = string
  default = "CHANGE_ME.us.auth0.com"
}

variable "auth0_client_id" {
  type    = string
  default = "CHANGE_ME"
}

variable "auth0_audience" {
  type    = string
  default = "https://pizza-tracker-api"
}

variable "geocoding_provider" {
  type    = string
  default = "stub"
}

variable "ai_tagging_provider" {
  type    = string
  default = "stub"
}

variable "concierge_llm_provider" {
  type    = string
  default = "stub"
}

variable "backend_public_url" {
  description = "Stable public URL clients use to reach this environment's backend (its CloudFront distribution domain, see modules/cloudfront_app)."
  type        = string
}

variable "frontend_public_url" {
  description = "Stable public URL for this environment's frontend (its CloudFront distribution domain)."
  type        = string
}

variable "extra_backend_environment" {
  description = "Additional plain (non-secret) container environment variables for the backend."
  type        = list(object({ name = string, value = string }))
  default     = []
}

variable "extra_frontend_environment" {
  description = "Additional plain (non-secret) container environment variables for the frontend."
  type        = list(object({ name = string, value = string }))
  default     = []
}

variable "tags" {
  type    = map(string)
  default = {}
}
