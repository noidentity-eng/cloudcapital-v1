variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Project name for resource naming"
  type        = string
  default     = "cloudcapital-bff-test"
}

variable "vpc_id" {
  description = "VPC ID where resources will be created"
  type        = string
}

variable "public_subnet_ids" {
  description = "Public subnet IDs for ALB"
  type        = list(string)
}

variable "private_subnet_ids" {
  description = "Private subnet IDs for ECS tasks"
  type        = list(string)
}

variable "cluster_name" {
  description = "ECS cluster name"
  type        = string
  default     = "cc-ecs-test"
}

variable "container_port" {
  description = "Container port"
  type        = number
  default     = 8080
}

variable "acm_cert_arn" {
  description = "ACM certificate ARN for HTTPS listener (optional)"
  type        = string
  default     = null
}

variable "provider_base_url" {
  description = "Internal provider ALB URL"
  type        = string
}

variable "provider_aud" {
  description = "JWT audience for provider"
  type        = string
  default     = "cloudcapital-provider"
}

variable "jwt_iss" {
  description = "JWT issuer"
  type        = string
}

variable "jwt_kid" {
  description = "JWT key identifier"
  type        = string
}

variable "jwt_private_key_ssm_param_name" {
  description = "SSM Parameter name storing base64 PEM"
  type        = string
}

variable "desired_count" {
  description = "Desired number of ECS tasks"
  type        = number
  default     = 1
}

# Cognito (inbound) configuration
variable "cognito_region" {
  description = "AWS Cognito region"
  type        = string
}

variable "cognito_user_pool_id" {
  description = "Cognito User Pool ID"
  type        = string
}

variable "cognito_audience" {
  description = "Cognito App Client ID for ID tokens"
  type        = string
}

variable "image_tag" {
  description = "Docker image tag to deploy"
  type        = string
  default     = "latest-arm64"
}

variable "tags" {
  description = "Tags to apply to resources"
  type        = map(string)
  default = {
    Environment = "test"
    Project     = "cloudcapital"
    Service     = "bff"
  }
}
