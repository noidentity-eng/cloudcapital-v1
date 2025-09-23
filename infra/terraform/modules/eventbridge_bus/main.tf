terraform {
  required_providers {
    aws = { source = "hashicorp/aws" }
  }
}

variable "bus_name" { type = string }
variable "allowed_principal_accounts" {
  description = "AWS account IDs allowed to PutEvents to this bus"
  type        = list(string)
  default     = []
}
variable "enable_smoke_rule" { 
  type = bool
  default = true 
}
variable "smoke_log_retention_days" { 
  type = number
  default = 7 
}

data "aws_caller_identity" "current" {}

resource "aws_cloudwatch_event_bus" "this" {
  name = var.bus_name
}

# Resource policy: allow specific accounts to PutEvents, expressed via condition on aws:PrincipalAccount
resource "aws_cloudwatch_event_bus_policy" "allow_put_events" {
  event_bus_name = aws_cloudwatch_event_bus.this.name
  policy = jsonencode({
    Version = "2012-10-17",
    Statement = [
      {
        Sid: "AllowSpecificAccountsToPutEvents",
        Effect: "Allow",
        Principal: "*",
        Action: "events:PutEvents",
        Resource: aws_cloudwatch_event_bus.this.arn,
        Condition: {
          StringEquals: {
            "aws:PrincipalAccount": var.allowed_principal_accounts
          }
        }
      }
    ]
  })
}

# Optional: catch-all rule to CW Logs for smoke testing in the provider account
resource "aws_cloudwatch_log_group" "smoke" {
  count             = var.enable_smoke_rule ? 1 : 0
  name              = "/cloudcapital/${var.bus_name}/smoke"
  retention_in_days = var.smoke_log_retention_days
}

resource "aws_cloudwatch_event_rule" "catch_all" {
  count         = var.enable_smoke_rule ? 1 : 0
  name          = "${var.bus_name}-catch-all"
  description   = "Catch-all to validate events reach ${var.bus_name}"
  event_bus_name = aws_cloudwatch_event_bus.this.name
  # Only match events produced in this account to avoid log noise; adjust as desired.
  event_pattern = jsonencode({ "account": [ data.aws_caller_identity.current.account_id ] })
}

resource "aws_cloudwatch_event_target" "to_logs" {
  count          = var.enable_smoke_rule ? 1 : 0
  rule           = aws_cloudwatch_event_rule.catch_all[0].name
  event_bus_name = aws_cloudwatch_event_bus.this.name
  arn            = aws_cloudwatch_log_group.smoke[0].arn
}

output "event_bus_name" { value = aws_cloudwatch_event_bus.this.name }
output "event_bus_arn"  { value = aws_cloudwatch_event_bus.this.arn }
