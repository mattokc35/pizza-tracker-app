output "address" {
  value = aws_db_instance.main.address
}

output "port" {
  value = aws_db_instance.main.port
}

output "env_secret_arns" {
  description = "Map of environment -> Secrets Manager ARN holding that environment's DB connection info/DATABASE_URL."
  value       = { for k, v in aws_secretsmanager_secret.env_db : k => v.arn }
}
