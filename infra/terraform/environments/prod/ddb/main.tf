# Item shapes (examples):
# TENANT config:
#   PK="TENANT#<tenant_id>", SK="CONFIG#v1", role_arn, external_id,
#   cur.{athena_database,athena_table,workgroup,output_s3_uri}, org.payer_account_id
#
# SESSION (with TTL):
#   PK="TENANT#<tenant_id>", SK="SESSION#<session_id>", ttl=<epoch_seconds>, device_id, user_id
#
# Reverse lookups via GSI1:
#   GSI1PK="ROLE#<normalized_role_arn>", GSI1SK="TENANT#<tenant_id>"
#   GSI1PK="USER#<user_id>",            GSI1SK="TENANT#<tenant_id>"

locals {
  table_name = var.table_name != "" ? var.table_name : "cloudcapital-core-prod"
}

resource "aws_dynamodb_table" "core" {
  name         = local.table_name
  billing_mode = "PAY_PER_REQUEST"

  hash_key = "PK"
  range_key = "SK"

  attribute { name = "PK";     type = "S" }
  attribute { name = "SK";     type = "S" }
  attribute { name = "GSI1PK"; type = "S" }
  attribute { name = "GSI1SK"; type = "S" }

  global_secondary_index {
    name               = "GSI1"
    hash_key           = "GSI1PK"
    range_key          = "GSI1SK"
    projection_type    = "ALL"
  }

  ttl {
    attribute_name = "ttl"
    enabled        = true
  }

  server_side_encryption { enabled = true }
  point_in_time_recovery { enabled = true }

  tags = {
    env = "prod"
    app = "cloudcapital"
  }
}

output "table_name" { value = aws_dynamodb_table.core.name }
output "table_arn"  { value = aws_dynamodb_table.core.arn }


