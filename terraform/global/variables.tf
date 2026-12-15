variable "project" {
  type    = string
  default = "pizza-tracker"
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "github_repo" {
  type    = string
  default = "mattokc35/pizza-tracker-app"
}

variable "state_bucket_name" {
  description = <<-EOT
    Actual Terraform state bucket name (includes the AWS account ID
    suffix added by terraform/bootstrap). No default on purpose: a
    plausible-looking fallback here previously caused the OIDC deploy
    role's IAM policy to be scoped to a bucket ARN that doesn't exist.
    Get the real value with `cd terraform/bootstrap && terraform
    output -raw state_bucket_name`, or supply it via a gitignored
    state.auto.tfvars (see state.auto.tfvars.example).
  EOT
  type        = string
}

variable "lock_table_name" {
  description = "Must match the table created by terraform/bootstrap."
  type        = string
  default     = "pizza-tracker-terraform-locks"
}
