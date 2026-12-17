output "frontend_url" {
  value = "https://${module.cloudfront_app.frontend_domain_name}"
}

output "backend_url" {
  value = "https://${module.cloudfront_app.backend_domain_name}"
}

output "ecs_backend_service_name" {
  value = module.ecs_service.backend_service_name
}

output "ecs_frontend_service_name" {
  value = module.ecs_service.frontend_service_name
}

output "photos_bucket_name" {
  value = module.photos.bucket_name
}

output "photos_cloudfront_domain" {
  value = module.photos.cloudfront_domain
}
