output "table_name" {
  description = "Name of the DynamoDB table"
  value       = aws_dynamodb_table.core_table.name
}

output "table_arn" {
  description = "ARN of the DynamoDB table"
  value       = aws_dynamodb_table.core_table.arn
}

output "access_role_arn" {
  description = "ARN of the IAM role for DynamoDB access"
  value       = aws_iam_role.ddb_access_role.arn
}














