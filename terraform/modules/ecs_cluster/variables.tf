variable "project" {
  type    = string
  default = "pizza-tracker"
}

variable "tags" {
  type    = map(string)
  default = {}
}
