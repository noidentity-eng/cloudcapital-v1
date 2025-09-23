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

variable "ecs_cluster_name" {
  type    = string
  default = "cloudcapital-ecs-cluster-test"
}

variable "name_prefix" {
  type    = string
  default = "bff-test"
}

variable "container_port" {
  type    = number
  default = 8080
}

variable "image_repo" {
  type = string
}

variable "image_tag" {
  type = string
}

variable "desired_count_stable" {
  type    = number
  default = 1
}

variable "desired_count_canary" {
  type    = number
  default = 0
}

variable "alb_canary_weights" {
  type = object({ stable = number, canary = number })
  default = { stable = 100, canary = 0 }
}

# Env wiring
variable "ddb_table_name" {
  type    = string
  default = "cloudcapital-core-test"
}

variable "aws_provider_url" {
  type = string
}

variable "cognito_region" {
  type = string
}

variable "cognito_user_pool_id" {
  type = string
}

variable "cognito_app_client_id" {
  type = string
}

# JWT Configuration
variable "jwt_private_key_ssm_param_name" {
  type        = string
  description = "SSM Parameter name storing base64 PEM"
}

variable "jwt_kid" {
  type        = string
  description = "JWT key identifier"
}

variable "jwt_iss" {
  type        = string
  description = "JWT issuer"
}