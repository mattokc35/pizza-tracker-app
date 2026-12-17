# Terraform state backend bootstrap.
#
# Terraform's S3 backend + DynamoDB lock table must exist *before* the
# main `terraform/global` / `terraform/environments` configs can use them
# as their backend. This config has no remote backend of its own (local
# state only) and is meant to be applied exactly once, by hand, with the
# user's own AWS credentials — see docs/AWS_OIDC_BOOTSTRAP.md.
#
# After this is applied, everything else (including the GitHub OIDC
# provider/role created in terraform/global) can be managed entirely via
# CI using the S3 backend configured here.

terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

# S3 bucket names are globally unique across *all* AWS accounts, not just
# this one — a generic name like "pizza-tracker-terraform-state" is very
# likely already taken by an unrelated AWS customer. Suffixing with the
# account ID guarantees uniqueness without the user having to pick their
# own name.
data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "tf_state" {
  bucket = "${var.state_bucket_name}-${data.aws_caller_identity.current.account_id}"

  # Protect against accidental `terraform destroy` of the state bucket
  # itself — this is as close to a "break glass" resource as it gets.
  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_s3_bucket_versioning" "tf_state" {
  bucket = aws_s3_bucket.tf_state.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "tf_state" {
  bucket = aws_s3_bucket.tf_state.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "tf_state" {
  bucket                  = aws_s3_bucket.tf_state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_dynamodb_table" "tf_lock" {
  name         = var.lock_table_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "LockID"

  attribute {
    name = "LockID"
    type = "S"
  }
}
