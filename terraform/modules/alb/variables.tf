variable "project" {
  type    = string
  default = "pizza-tracker"
}

variable "vpc_id" {
  type = string
}

variable "public_subnet_ids" {
  type = list(string)
}

variable "fargate_security_group_id" {
  type = string
}

variable "listener_port_range_start" {
  description = "Lowest port used by any environment's frontend/backend ALB listener."
  type        = number
  default     = 8010
}

variable "listener_port_range_end" {
  description = "Highest port used by any environment's frontend/backend ALB listener."
  type        = number
  default     = 8031
}

variable "tags" {
  type    = map(string)
  default = {}
}
