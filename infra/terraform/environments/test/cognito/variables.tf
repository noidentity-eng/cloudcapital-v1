variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "domain_prefix" {
  description = "Domain prefix for Cognito Hosted UI"
  type        = string
  default     = "cloudcapital-test"
}

variable "callback_urls" {
  description = "List of callback URLs for the app client"
  type        = list(string)
  default     = ["http://localhost:5317/callback"]
}

variable "logout_urls" {
  description = "List of logout URLs for the app client"
  type        = list(string)
  default     = ["http://localhost:5317/logout"]
}

variable "name_suffix" {
  description = "Suffix for resource names"
  type        = string
  default     = "test"
}