variable "alb_name" {
  description = "Name of the Application Load Balancer"
  type        = string
}

variable "vpc_id" {
  description = "ID of the VPC"
  type        = string
}

variable "subnet_ids" {
  description = "List of subnet IDs"
  type        = list(string)
}

variable "target_port" {
  description = "Port of the target"
  type        = number
  default     = 8080
}

variable "stable_target_group_name" {
  description = "Name of the stable target group"
  type        = string
}

variable "canary_target_group_name" {
  description = "Name of the canary target group"
  type        = string
}

variable "stable_weight" {
  description = "Weight for stable target group"
  type        = number
  default     = 100
}

variable "canary_weight" {
  description = "Weight for canary target group"
  type        = number
  default     = 0
}

variable "tags" {
  description = "Tags to apply to resources"
  type        = map(string)
  default     = {}
}














