variable "ecs_cluster_name" {
  type    = string
  default = "cloudcapital-ecs-cluster-test"
}

variable "name_prefix" {
  type    = string
  default = "aws-provider-test"
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
}

variable "container_port" {
  type    = number
  default = 8080
}

variable "desired_count_stable" {
  type    = number
  default = 1
}

variable "desired_count_canary" {
  type    = number
  default = 0
}

variable "image_repo" {
  type = string
}

variable "image_tag" {
  type = string
}

variable "health_check_path" {
  type    = string
  default = "/healthz"
}

variable "alb_canary_weights" {
  type = object({ stable = number, canary = number })
  default = { stable = 100, canary = 0 }
}

variable "customer_role_arn" {
  type    = string
  default = ""
}

variable "ddb_table_name" {
  type    = string
  default = "cloudcapital-core-test"
}