# Network module (shared across all 3 environments).
#
# Budget/security tradeoffs (see docs root README in terraform/global and
# the Phase 8 plan): no NAT Gateway. RDS + the Redis sidecars that don't
# need internet live in *private* subnets (route to the VPC only). ECS
# Fargate app tasks live in *public* subnets with public IPs assigned so
# they can reach Auth0/OpenAI/Google Maps without paying for a NAT
# Gateway. Security groups are the real boundary: the RDS SG only accepts
# inbound from the Fargate task SG, and the Fargate task SG only accepts
# inbound on the app port from the ALB-less direct-to-CloudFront/ALB path
# (see ecs_service module for the per-service ingress rule).

terraform {
  required_version = ">= 1.6"
}

data "aws_availability_zones" "available" {
  state = "available"
}

resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(var.tags, {
    Name = "${var.project}-vpc"
  })
}

resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = merge(var.tags, {
    Name = "${var.project}-igw"
  })
}

# Public subnets: ECS Fargate app/Redis tasks. Auto-assign public IPs so
# tasks can reach the internet directly (no NAT Gateway).
resource "aws_subnet" "public" {
  count                   = length(var.public_subnet_cidrs)
  vpc_id                  = aws_vpc.main.id
  cidr_block              = var.public_subnet_cidrs[count.index]
  availability_zone       = data.aws_availability_zones.available.names[count.index]
  map_public_ip_on_launch = true

  tags = merge(var.tags, {
    Name = "${var.project}-public-${count.index}"
  })
}

# Private subnets: RDS only. No route to the internet gateway or a NAT
# Gateway — RDS never needs outbound internet access.
resource "aws_subnet" "private" {
  count             = length(var.private_subnet_cidrs)
  vpc_id            = aws_vpc.main.id
  cidr_block        = var.private_subnet_cidrs[count.index]
  availability_zone = data.aws_availability_zones.available.names[count.index]

  tags = merge(var.tags, {
    Name = "${var.project}-private-${count.index}"
  })
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }

  tags = merge(var.tags, {
    Name = "${var.project}-public-rt"
  })
}

resource "aws_route_table_association" "public" {
  count          = length(aws_subnet.public)
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public.id
}

# Private route table intentionally has no internet/NAT route — RDS-only
# subnets stay fully isolated from the internet.
resource "aws_route_table" "private" {
  vpc_id = aws_vpc.main.id

  tags = merge(var.tags, {
    Name = "${var.project}-private-rt"
  })
}

resource "aws_route_table_association" "private" {
  count          = length(aws_subnet.private)
  subnet_id      = aws_subnet.private[count.index].id
  route_table_id = aws_route_table.private.id
}

# ---------------------------------------------------------------------
# Security groups
# ---------------------------------------------------------------------

resource "aws_security_group" "fargate_tasks" {
  name        = "${var.project}-fargate-tasks"
  description = "ECS Fargate app/Redis tasks (all environments)"
  vpc_id      = aws_vpc.main.id

  # Inbound app-port traffic is opened per-environment in the ecs_service
  # module (CloudFront/clients hit the task's public IP on the app port
  # directly — no ALB, to stay in budget). Redis is only reachable from
  # within this same security group (sidecar <-> app container).
  egress {
    description = "All outbound (Auth0/OpenAI/Google Maps/ECR/S3 APIs)"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(var.tags, {
    Name = "${var.project}-fargate-tasks"
  })
}

resource "aws_security_group_rule" "fargate_self_ingress" {
  description              = "Allow app and Redis sidecar traffic within the same tasks SG"
  type                     = "ingress"
  from_port                = 0
  to_port                  = 65535
  protocol                 = "tcp"
  security_group_id        = aws_security_group.fargate_tasks.id
  source_security_group_id = aws_security_group.fargate_tasks.id
}

resource "aws_security_group" "rds" {
  name        = "${var.project}-rds"
  description = "Shared RDS instance (all environments) - inbound restricted to Fargate tasks only"
  vpc_id      = aws_vpc.main.id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(var.tags, {
    Name = "${var.project}-rds"
  })
}

resource "aws_security_group_rule" "rds_from_fargate" {
  description              = "Postgres from Fargate app tasks only"
  type                     = "ingress"
  from_port                = 5432
  to_port                  = 5432
  protocol                 = "tcp"
  security_group_id        = aws_security_group.rds.id
  source_security_group_id = aws_security_group.fargate_tasks.id
}

# ---------------------------------------------------------------------
# VPC endpoints for S3/ECR — keeps ECR image pulls and S3 access off the
# public internet path even though tasks have public IPs, and avoids
# adding further NAT-like cost for well-known, high-traffic AWS APIs.
# ---------------------------------------------------------------------

resource "aws_vpc_endpoint" "s3" {
  vpc_id            = aws_vpc.main.id
  service_name      = "com.amazonaws.${var.aws_region}.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = [aws_route_table.public.id, aws_route_table.private.id]

  tags = merge(var.tags, {
    Name = "${var.project}-s3-endpoint"
  })
}

resource "aws_security_group" "vpc_endpoints" {
  name        = "${var.project}-vpc-endpoints"
  description = "Interface VPC endpoints (ECR API/DKR, CloudWatch Logs)"
  vpc_id      = aws_vpc.main.id

  ingress {
    description     = "HTTPS from Fargate tasks"
    from_port       = 443
    to_port         = 443
    protocol        = "tcp"
    security_groups = [aws_security_group.fargate_tasks.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(var.tags, {
    Name = "${var.project}-vpc-endpoints"
  })
}

resource "aws_vpc_endpoint" "ecr_api" {
  vpc_id              = aws_vpc.main.id
  service_name        = "com.amazonaws.${var.aws_region}.ecr.api"
  vpc_endpoint_type   = "Interface"
  subnet_ids          = aws_subnet.public[*].id
  security_group_ids  = [aws_security_group.vpc_endpoints.id]
  private_dns_enabled = true

  tags = merge(var.tags, {
    Name = "${var.project}-ecr-api-endpoint"
  })
}

resource "aws_vpc_endpoint" "ecr_dkr" {
  vpc_id              = aws_vpc.main.id
  service_name        = "com.amazonaws.${var.aws_region}.ecr.dkr"
  vpc_endpoint_type   = "Interface"
  subnet_ids          = aws_subnet.public[*].id
  security_group_ids  = [aws_security_group.vpc_endpoints.id]
  private_dns_enabled = true

  tags = merge(var.tags, {
    Name = "${var.project}-ecr-dkr-endpoint"
  })
}

resource "aws_vpc_endpoint" "logs" {
  vpc_id              = aws_vpc.main.id
  service_name        = "com.amazonaws.${var.aws_region}.logs"
  vpc_endpoint_type   = "Interface"
  subnet_ids          = aws_subnet.public[*].id
  security_group_ids  = [aws_security_group.vpc_endpoints.id]
  private_dns_enabled = true

  tags = merge(var.tags, {
    Name = "${var.project}-logs-endpoint"
  })
}
