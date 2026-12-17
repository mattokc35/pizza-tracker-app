# Per-environment CloudFront distributions in front of the shared ALB's
# dedicated frontend/backend listener ports (see modules/alb,
# modules/ecs_service). Gives every environment a stable, free-HTTPS
# `*.cloudfront.net` public URL — used directly for Auth0 callback URLs
# until a custom domain is purchased — without needing Route53/ACM.
#
# The ALB origin is plain HTTP (CloudFront terminates TLS at the edge);
# the ALB security group only accepts inbound from CloudFront's
# origin-facing IP range (see modules/alb), so the ALB is not otherwise
# reachable from the open internet.

terraform {
  required_version = ">= 1.6"
}

locals {
  name = "${var.project}-${var.environment}"
}

resource "aws_cloudfront_distribution" "frontend" {
  enabled             = true
  comment             = "${local.name} frontend"
  default_root_object = ""

  origin {
    domain_name = var.alb_dns_name
    origin_id   = "${local.name}-frontend-origin"
    custom_origin_config {
      http_port              = var.frontend_port
      https_port             = 443
      origin_protocol_policy = "http-only"
      origin_ssl_protocols   = ["TLSv1.2"]
    }
  }

  default_cache_behavior {
    target_origin_id       = "${local.name}-frontend-origin"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods         = ["GET", "HEAD"]

    # Next.js app: don't cache at the edge by default (dynamic
    # SSR/auth-cookie-dependent pages); forward everything through.
    forwarded_values {
      query_string = true
      headers      = ["*"]
      cookies {
        forward = "all"
      }
    }
    min_ttl     = 0
    default_ttl = 0
    max_ttl     = 0
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }

  tags = var.tags
}

resource "aws_cloudfront_distribution" "backend" {
  enabled = true
  comment = "${local.name} backend API"

  origin {
    domain_name = var.alb_dns_name
    origin_id   = "${local.name}-backend-origin"
    custom_origin_config {
      http_port              = var.backend_port
      https_port             = 443
      origin_protocol_policy = "http-only"
      origin_ssl_protocols   = ["TLSv1.2"]
    }
  }

  default_cache_behavior {
    target_origin_id       = "${local.name}-backend-origin"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods         = ["GET", "HEAD"]

    # API responses: no edge caching, forward auth headers/cookies as-is.
    forwarded_values {
      query_string = true
      headers      = ["Authorization", "Content-Type", "Origin"]
      cookies {
        forward = "all"
      }
    }
    min_ttl     = 0
    default_ttl = 0
    max_ttl     = 0
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }

  tags = var.tags
}
