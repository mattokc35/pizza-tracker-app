output "vpc_id" {
  value = aws_vpc.main.id
}

output "public_subnet_ids" {
  value = aws_subnet.public[*].id
}

output "private_subnet_ids" {
  value = aws_subnet.private[*].id
}

output "fargate_tasks_security_group_id" {
  description = "Security group shared by every environment's ECS Fargate app+Redis tasks."
  value       = aws_security_group.fargate_tasks.id
}

output "rds_security_group_id" {
  value = aws_security_group.rds.id
}
