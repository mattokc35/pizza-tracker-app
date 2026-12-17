# Shared Application Load Balancer (ALB) — one ALB for all 3 environments.
#
# Why an ALB at all, given the "no NAT Gateway" budget decision: Fargate
# tasks in public subnets get a *new* public IP on every deploy/restart,
# so there is no stable address a client (browser, Auth0 callback,
# CloudFront origin) could point at without one. A single shared ALB
# gives every environment's frontend/backend a stable internal target;
# each environment then gets its own CloudFront distribution (see
# modules/cloudfront_app) in front of the relevant ALB listener, which
# also provides free HTTPS on the default *.cloudfront.net domain without
# needing ACM/Route53. One ALB (not one per environment, and not one per
# app) keeps this to a single additional fixed-cost line item.
#
# Each environment gets 2 dedicated listener ports (frontend, backend) on
# this one ALB — see modules/ecs_service — rather than host/path-based
# routing, since there's no custom domain yet to route on.

terraform {
  required_version = ">= 1.6"
}

data "aws_ec2_managed_prefix_list" "cloudfront" {
  name = "com.amazonaws.global.cloudfront.origin-facing"
}

resource "aws_security_group" "alb" {
  name        = "${var.project}-alb"
  description = "Shared ALB - inbound restricted to CloudFronts origin-facing IP ranges only"
  vpc_id      = var.vpc_id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = var.tags
}

resource "aws_security_group_rule" "alb_from_cloudfront" {
  description       = "HTTP from CloudFront edge locations only - every env and app listener port"
  type              = "ingress"
  from_port         = var.listener_port_range_start
  to_port           = var.listener_port_range_end
  protocol          = "tcp"
  security_group_id = aws_security_group.alb.id
  prefix_list_ids   = [data.aws_ec2_managed_prefix_list.cloudfront.id]
}

resource "aws_security_group_rule" "alb_to_fargate" {
  description              = "ALB to Fargate app and frontend tasks"
  type                     = "egress"
  from_port                = 0
  to_port                  = 65535
  protocol                 = "tcp"
  security_group_id        = var.fargate_security_group_id
  source_security_group_id = aws_security_group.alb.id
}

resource "aws_security_group_rule" "fargate_from_alb" {
  description              = "Fargate app and frontend tasks, from ALB"
  type                     = "ingress"
  from_port                = 0
  to_port                  = 65535
  protocol                 = "tcp"
  security_group_id        = var.fargate_security_group_id
  source_security_group_id = aws_security_group.alb.id
}

resource "aws_lb" "main" {
  name               = "${var.project}-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets            = var.public_subnet_ids

  # No NAT/second AZ cost concerns here — ALBs are a fixed per-hour price
  # regardless of AZ count, and 2 AZs are required.
  tags = var.tags
}
