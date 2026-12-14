output "deploy_role_arn" {
  description = "Pass this to aws-actions/configure-aws-credentials' role-to-assume in every workflow."
  value       = aws_iam_role.deploy.arn
}
