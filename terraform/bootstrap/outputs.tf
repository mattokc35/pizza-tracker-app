output "state_bucket_name" {
  description = "Name of the S3 bucket holding Terraform state. Use this in backend.hcl files for terraform/global and terraform/environments."
  value       = aws_s3_bucket.tf_state.bucket
}

output "lock_table_name" {
  description = "Name of the DynamoDB table used for Terraform state locking."
  value       = aws_dynamodb_table.tf_lock.name
}
