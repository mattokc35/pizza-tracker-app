variable "project" {
  type    = string
  default = "pizza-tracker"
}

variable "environment" {
  type = string
}

variable "alb_dns_name" {
  type = string
}

variable "frontend_port" {
  type = number
}

variable "backend_port" {
  type = number
}

variable "tags" {
  type    = map(string)
  default = {}
}
