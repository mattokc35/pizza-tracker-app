output "frontend_domain_name" {
  value = aws_cloudfront_distribution.frontend.domain_name
}

output "backend_domain_name" {
  value = aws_cloudfront_distribution.backend.domain_name
}
