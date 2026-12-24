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
  description = <<-EOT
    Actual Terraform state bucket name (includes the AWS account ID
    suffix added by terraform/bootstrap). No default on purpose: a
    plausible-looking fallback here previously caused environments to
    silently read/scope against a bucket that doesn't exist. Get the
    real value with `cd terraform/bootstrap && terraform output -raw
    state_bucket_name`, or supply it via a gitignored
    state.auto.tfvars (see state.auto.tfvars.example).
  EOT
  type        = string
}

variable "lock_table_name" {
  description = "Must match the table created by terraform/bootstrap."
  type        = string
  default     = "pizza-tracker-terraform-locks"
}

variable "state_bucket_region" {
  description = <<-EOT
    Region the Terraform state bucket/lock table actually live in
    (terraform/bootstrap's aws_region). This is intentionally separate
    from var.aws_region (the region this environment's infrastructure
    is deployed in) because the two can differ, e.g. if the bucket
    name you first picked was already taken in one region and you
    re-bootstrapped in another.
  EOT
  type        = string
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
  description = "Secrets Manager ARN holding this environment's Auth0 client secret/OpenAI key/Google Maps key/Google Places key/Sentry DSN. Leave empty until the user has created the real Auth0 app + populated the secret (see docs/AUTH0_SETUP.md) — every integration stays in stub mode until then. The google_places_api_key entry is only needed when running the one-time scripts/import_places_backfill.py job (see docs/PLACES_IMPORT.md)."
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
