variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "aws_profile" {
  description = "AWS profile to use"
  type        = string
  default     = "cloudcapital-test"
}

variable "table_name" {
  description = "Name of the DynamoDB table"
  type        = string
  default     = "cloudcapital-core-test"
}

variable "tags" {
  description = "Tags to apply to resources"
  type        = map(string)
  default = {
    env = "test"
    app = "cloudcapital"
  }
}