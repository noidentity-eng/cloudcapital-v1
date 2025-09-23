# DynamoDB Tables for AWS Provider

# Tenants Table - stores tenant configurations
resource "aws_dynamodb_table" "tenants" {
  name           = "${var.name_prefix}-tenants"
  billing_mode   = "PAY_PER_REQUEST"
  hash_key       = "PK"

  attribute {
    name = "PK"
    type = "S"
  }

  attribute {
    name = "role_arn"
    type = "S"
  }

  # GSI for role_arn lookups
  global_secondary_index {
    name            = "gsi_role_arn"
    hash_key        = "role_arn"
    projection_type = "ALL"
  }

  # TTL for automatic cleanup of expired items
  ttl {
    attribute_name = "ttl"
    enabled        = true
  }

  # Point-in-time recovery
  point_in_time_recovery {
    enabled = true
  }

  # Server-side encryption
  server_side_encryption {
    enabled = true
  }

  tags = var.tags
}

# CachedCost Table - stores computed cost data
resource "aws_dynamodb_table" "cached_cost" {
  name           = "${var.name_prefix}-cached-cost"
  billing_mode   = "PAY_PER_REQUEST"
  hash_key       = "PK"
  range_key      = "SK"

  attribute {
    name = "PK"
    type = "S"
  }

  attribute {
    name = "SK"
    type = "S"
  }

  # GSI for quick "latest" lookup
  global_secondary_index {
    name            = "GSI1"
    hash_key        = "PK"
    range_key       = "GSI1SK"
    projection_type = "ALL"
  }

  attribute {
    name = "GSI1SK"
    type = "S"
  }

  # TTL for automatic cleanup of expired items
  ttl {
    attribute_name = "ttl"
    enabled        = true
  }

  # Point-in-time recovery
  point_in_time_recovery {
    enabled = true
  }

  # Server-side encryption
  server_side_encryption {
    enabled = true
  }

  tags = var.tags
}

# IAM Policy for DynamoDB access
resource "aws_iam_policy" "dynamodb_policy" {
  name        = "${var.name_prefix}-dynamodb-policy"
  description = "DynamoDB access policy for AWS Provider"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "dynamodb:GetItem",
          "dynamodb:PutItem",
          "dynamodb:UpdateItem",
          "dynamodb:DeleteItem",
          "dynamodb:Query",
          "dynamodb:Scan"
        ]
        Resource = [
          aws_dynamodb_table.tenants.arn,
          "${aws_dynamodb_table.tenants.arn}/index/*",
          aws_dynamodb_table.cached_cost.arn,
          "${aws_dynamodb_table.cached_cost.arn}/index/*"
        ]
      }
    ]
  })

  tags = var.tags
}

# Attach DynamoDB policy to task role
resource "aws_iam_role_policy_attachment" "task_dynamodb_policy" {
  role       = aws_iam_role.task_role.name
  policy_arn = aws_iam_policy.dynamodb_policy.arn
}
