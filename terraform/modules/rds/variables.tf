variable "project" {
  type    = string
  default = "pizza-tracker"
}

variable "aws_region" {
  type = string
}

variable "instance_class" {
  description = "RDS instance class. db.t4g.micro keeps this within the ~$40/mo budget."
  type        = string
  default     = "db.t4g.micro"
}

variable "private_subnet_ids" {
  type = list(string)
}

variable "rds_security_group_id" {
  type = string
}

variable "fargate_subnet_ids" {
  description = "Public subnet IDs used to run the one-off db-init Fargate task."
  type        = list(string)
}

variable "fargate_security_group_id" {
  description = "Security group shared with app tasks — already allowed to reach RDS on 5432 (see modules/network)."
  type        = string
}

variable "ecs_cluster_arn" {
  type = string
}

variable "deletion_protection" {
  type    = bool
  default = true
}

variable "backup_retention_period" {
  description = <<-EOT
    Automated backup retention in days. Defaults to 1 because new/Free
    Tier-restricted AWS accounts reject CreateDBInstance with
    FreeTierRestrictionError for any value above the free tier's
    allowance. Raise this (e.g. to 7) once the account is no longer
    Free Tier-restricted.
  EOT
  type        = number
  default     = 1
}

variable "environments" {
  description = "Map of environment name -> { db_name } for the logical databases to provision on the shared instance."
  type = map(object({
    db_name = string
  }))
  default = {
    dev = {
      db_name = "pizza_dev"
    }
    staging = {
      db_name = "pizza_staging"
    }
    prod = {
      db_name = "pizza_prod"
    }
  }
}

variable "tags" {
  type    = map(string)
  default = {}
}
