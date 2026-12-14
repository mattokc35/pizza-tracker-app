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
  description = "Must match the bucket created by terraform/bootstrap."
  type        = string
  default     = "pizza-tracker-terraform-state"
}

variable "lock_table_name" {
  description = "Must match the table created by terraform/bootstrap."
  type        = string
  default     = "pizza-tracker-terraform-locks"
}
