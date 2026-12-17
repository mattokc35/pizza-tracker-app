variable "project" {
  type    = string
  default = "pizza-tracker"
}

variable "github_repo" {
  description = "owner/repo, used to scope the OIDC trust policy."
  type        = string
  default     = "mattokc35/pizza-tracker-app"
}

variable "state_bucket_name" {
  type = string
}

variable "lock_table_name" {
  type = string
}

variable "tags" {
  type    = map(string)
  default = {}
}
