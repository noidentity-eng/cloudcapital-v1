resource "aws_dynamodb_table" "core_table" {
  name           = var.table_name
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

  # GSI for session lookups
  attribute {
    name = "GSI1PK"
    type = "S"
  }

  global_secondary_index {
    name     = "GSI1"
    hash_key = "GSI1PK"
  }

  # TTL attribute
  ttl {
    attribute_name = "ttl"
    enabled        = true
  }

  tags = var.tags
}

# IAM role for DynamoDB access
resource "aws_iam_role" "ddb_access_role" {
  name = "${var.table_name}-access-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "ecs-tasks.amazonaws.com"
        }
      }
    ]
  })

  tags = var.tags
}

resource "aws_iam_role_policy" "ddb_access_policy" {
  name = "${var.table_name}-access-policy"
  role = aws_iam_role.ddb_access_role.id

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
          aws_dynamodb_table.core_table.arn,
          "${aws_dynamodb_table.core_table.arn}/index/*"
        ]
      }
    ]
  })
}














