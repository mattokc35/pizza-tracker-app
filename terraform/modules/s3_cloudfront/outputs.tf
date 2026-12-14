output "bucket_name" {
  value = aws_s3_bucket.photos.bucket
}

output "bucket_arn" {
  value = aws_s3_bucket.photos.arn
}

output "cloudfront_domain" {
  value = aws_cloudfront_distribution.photos.domain_name
}
