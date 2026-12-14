variable "project" {
  type    = string
  default = "pizza-tracker"
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "environment" {
  description = "dev | staging | prod"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be one of: dev, staging, prod."
  }
}

variable "state_bucket_name" {
  type    = string
  default = "pizza-tracker-terraform-state"
}

variable "lock_table_name" {
  type    = string
  default = "pizza-tracker-terraform-locks"
}

variable "frontend_port" {
  description = "This environment's dedicated ALB listener port for the frontend."
  type        = number
}

variable "backend_port" {
  description = "This environment's dedicated ALB listener port for the backend."
  type        = number
}

variable "desired_count" {
  description = "Initial ECS task count. dev/staging default to 0 (scale-to-zero); prod defaults to 1."
  type        = number
  default     = 1
}

variable "image_tag" {
  description = "Image tag to deploy, e.g. the environment name or a git SHA (set per-deploy from CI, not hardcoded in tfvars)."
  type        = string
  default     = "latest"
}

variable "app_secrets_arn" {
  description = "Secrets Manager ARN holding this environment's Auth0 client secret/OpenAI key/Google Maps key/Sentry DSN. Leave empty until the user has created the real Auth0 app + populated the secret (see docs/AUTH0_SETUP.md) — every integration stays in stub mode until then."
  type        = string
  default     = ""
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
