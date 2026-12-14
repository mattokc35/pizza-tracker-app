variable "aws_region" {
  description = "AWS region to create the Terraform state backend resources in."
  type        = string
  default     = "us-east-1"
}

variable "state_bucket_name" {
  description = "Globally-unique S3 bucket name to hold Terraform state for this project."
  type        = string
  default     = "pizza-tracker-terraform-state"
}

variable "lock_table_name" {
  description = "DynamoDB table name used for Terraform state locking."
  type        = string
  default     = "pizza-tracker-terraform-locks"
}
