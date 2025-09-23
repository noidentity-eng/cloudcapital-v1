# EventBridge rule to forward STS AssumeRole events to CloudCapital provider bus
# This monitors when the CloudCapital provider assumes the tenant's monitored role

variable "provider_bus_arn" {
  description = "ARN of the CloudCapital provider EventBridge bus"
  type        = string
  # Example: arn:aws:events:us-east-1:874962954977:event-bus/cloudcapital-test-event-bus
}

variable "tenant_monitored_role_arn" {
  description = "ARN of the tenant role that CloudCapital will assume for monitoring"
  type        = string
  # Example: arn:aws:iam::123456789012:role/CloudCapitalMonitoringRole
}

# EventBridge rule to capture STS AssumeRole events for the monitored role
resource "aws_cloudwatch_event_rule" "sts_assume_monitor" {
  name        = "cloudcapital-sts-assume-monitor"
  description = "Monitor STS AssumeRole events for CloudCapital provider access"

  event_pattern = jsonencode({
    source      = ["aws.sts"]
    detail-type = ["AWS API Call via CloudTrail"]
    detail = {
      eventName = ["AssumeRole"]
      requestParameters = {
        roleArn = [var.tenant_monitored_role_arn]
      }
    }
  })

  tags = {
    Name        = "CloudCapital STS Assume Monitor"
    Purpose     = "Monitor CloudCapital provider role assumptions"
    ManagedBy   = "CloudCapital Tenant Setup"
  }
}

# EventBridge target to forward events to the provider bus
resource "aws_cloudwatch_event_target" "to_provider_bus" {
  rule      = aws_cloudwatch_event_rule.sts_assume_monitor.name
  target_id = "CloudCapitalProviderBus"
  arn       = var.provider_bus_arn
}

# Output the rule ARN for reference
output "sts_monitor_rule_arn" {
  description = "ARN of the STS AssumeRole monitoring rule"
  value       = aws_cloudwatch_event_rule.sts_assume_monitor.arn
}

output "sts_monitor_rule_name" {
  description = "Name of the STS AssumeRole monitoring rule"
  value       = aws_cloudwatch_event_rule.sts_assume_monitor.name
}
