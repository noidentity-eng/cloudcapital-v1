output "log_group_name" {
  value       = try(aws_cloudwatch_log_group.smoke[0].name, null)
  description = "Smoke log group (if enabled)"
}
