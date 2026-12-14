variable "project" {
  type    = string
  default = "pizza-tracker"
}

variable "environment" {
  type = string
}

variable "cors_allowed_origins" {
  description = "Origins allowed to PUT/GET photos directly (presigned uploads from the browser). Should include this environment's frontend CloudFront domain."
  type        = list(string)
  default     = ["*"]
}

variable "tags" {
  type    = map(string)
  default = {}
}
