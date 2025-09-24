
# Data source to get the provider target group from BFF ALB
data "terraform_remote_state" "bff" {
  backend = "s3"
  config = {
    bucket = "tf-cloudcapital-test"
    key    = "test/apps/bff/terraform.tfstate"
    region = "us-east-1"
  }
}

# CloudWatch Logs
resource "aws_cloudwatch_log_group" "this" {
  name              = var.name_prefix
  retention_in_days = 14
}

# ECR repo (create if missing)
resource "aws_ecr_repository" "repo" {
  name                 = var.name_prefix
  image_tag_mutability = "MUTABLE"
  force_delete         = true
  image_scanning_configuration { scan_on_push = true }
}

# Security groups - ALB security group removed since using BFF ALB

resource "aws_security_group" "svc_sg" {
  name        = "${var.name_prefix}-svc-sg"
  description = "Service SG"
  vpc_id      = var.vpc_id

  egress {
    cidr_blocks = ["0.0.0.0/0"]
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
  }
}

resource "aws_vpc_security_group_ingress_rule" "svc_from_alb" {
  security_group_id = aws_security_group.svc_sg.id
  referenced_security_group_id = data.terraform_remote_state.bff.outputs.alb_security_group_id
  from_port         = var.container_port
  to_port           = var.container_port
  ip_protocol       = "tcp"
}

# Internal ALB and related resources removed - now using BFF ALB with path-based routing

# IAM: task execution (ECR pulls + logs)
data "aws_iam_policy_document" "exec_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}
resource "aws_iam_role" "exec_role" {
  name               = "${var.name_prefix}-exec-role"
  assume_role_policy = data.aws_iam_policy_document.exec_assume.json
}
resource "aws_iam_role_policy_attachment" "exec_ecr" {
  role       = aws_iam_role.exec_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

# IAM: task role (CE + Forecast + optional STS AssumeRole)
data "aws_iam_policy_document" "task" {
  statement {
    sid     = "CostExplorer"
    actions = [
      "ce:GetCostAndUsage",
      "ce:GetCostForecast",
      "ce:GetSavingsPlansCoverage",
      "ce:GetSavingsPlansUtilization",
      "ce:GetReservationCoverage",
      "ce:GetReservationUtilization",
      "ce:GetAnomalies",
      "ce:GetAnomalyMonitors",
      "ce:GetAnomalySubscriptions"
    ]
    resources = ["*"]
  }
  statement {
    sid     = "Budgets"
    actions = [
      "budgets:DescribeBudgets",
      "budgets:DescribeBudgetPerformanceHistory"
    ]
    resources = ["*"]
  }
  statement {
    sid     = "Organizations"
    actions = ["organizations:ListAccounts"]
    resources = ["*"]
  }
  statement {
    sid     = "AthenaGlue"
    actions = [
      "athena:StartQueryExecution",
      "athena:GetQueryExecution",
      "athena:GetQueryResults",
      "athena:StopQueryExecution",
      "athena:ListQueryExecutions",
      "glue:GetDatabase",
      "glue:GetDatabases",
      "glue:GetTable",
      "glue:GetTables"
    ]
    resources = ["*"]
  }
  statement {
    sid     = "S3CURAccess"
    actions = [
      "s3:ListBucket",
      "s3:GetObject",
      "s3:GetBucketLocation",
      "s3:PutObject"
    ]
    resources = [
      "arn:aws:s3:::*",
      "arn:aws:s3:::*/*"
    ]
  }
  statement {
    sid     = "AssumeCustomerRoles"
    actions = ["sts:AssumeRole"]
    resources = ["arn:aws:iam::*:role/CloudCapitalMonitoredRole"]
  }
  statement {
    sid     = "DDBAccess"
    actions = [
      "dynamodb:GetItem",
      "dynamodb:Query",
      "dynamodb:PutItem",
      "dynamodb:UpdateItem"
    ]
    resources = [
      data.aws_dynamodb_table.core.arn,
      "${data.aws_dynamodb_table.core.arn}/index/*"
    ]
  }
  statement {
    sid     = "TenantsTableAccess"
    actions = [
      "dynamodb:GetItem",
      "dynamodb:PutItem",
      "dynamodb:UpdateItem"
    ]
    resources = [
      "arn:aws:dynamodb:${var.aws_region}:${data.aws_caller_identity.current.account_id}:table/${var.ddb_table_name}"
    ]
  }
  statement {
    sid     = "AllowDynamoReadForTenants"
    actions = [
      "dynamodb:DescribeTable",
      "dynamodb:GetItem",
      "dynamodb:Query"
    ]
    resources = [
      "arn:aws:dynamodb:${var.aws_region}:${data.aws_caller_identity.current.account_id}:table/${var.ddb_table_name}",
      "arn:aws:dynamodb:${var.aws_region}:${data.aws_caller_identity.current.account_id}:table/${var.ddb_table_name}/index/*"
    ]
  }
  statement {
    sid     = "AllowSTSWhoAmI"
    actions = [
      "sts:GetCallerIdentity"
    ]
    resources = ["*"]
  }
  statement {
    sid     = "EventBridgeAccess"
    actions = [
      "events:PutEvents"
    ]
    resources = [
      "arn:aws:events:${var.aws_region}:${data.aws_caller_identity.current.account_id}:event-bus/cloudcapital-test-event-bus"
    ]
  }
}

# Troubleshooting policy for specific tenant role assumption
data "aws_iam_policy_document" "troubleshooting_policy" {
  statement {
    sid     = "AllowAssumeTenantRole"
    actions = ["sts:AssumeRole"]
    resources = ["arn:aws:iam::941377115419:role/CloudCapitalMonitoredRole"]
    condition {
      test     = "StringEquals"
      variable = "sts:ExternalId"
      values   = ["Uvn96-YJ64ZUkjGCJUZP6YYyLwMXNBLnxOtoV5jjwdo"]
    }
  }
}
data "aws_iam_policy_document" "task_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

# Data sources
data "aws_caller_identity" "current" {}

# DynamoDB table lookup
data "aws_dynamodb_table" "core" {
  name = var.ddb_table_name
}
resource "aws_iam_role" "task_role" {
  name               = "${var.name_prefix}-task-role"
  assume_role_policy = data.aws_iam_policy_document.task_assume.json
}
resource "aws_iam_policy" "task_policy" {
  name   = "${var.name_prefix}-task-policy"
  policy = data.aws_iam_policy_document.task.json
}
resource "aws_iam_policy" "troubleshooting_policy" {
  name   = "${var.name_prefix}-troubleshooting-policy"
  policy = data.aws_iam_policy_document.troubleshooting_policy.json
}
resource "aws_iam_role_policy_attachment" "task_attach" {
  role       = aws_iam_role.task_role.name
  policy_arn = aws_iam_policy.task_policy.arn
}
resource "aws_iam_role_policy_attachment" "task_troubleshooting_attach" {
  role       = aws_iam_role.task_role.name
  policy_arn = aws_iam_policy.troubleshooting_policy.arn
}

# Task Definition
resource "aws_ecs_task_definition" "td" {
  family                   = var.name_prefix
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "1024"
  memory                   = "2048"
  execution_role_arn       = aws_iam_role.exec_role.arn
  task_role_arn            = aws_iam_role.task_role.arn
  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "ARM64"
  }

  container_definitions = jsonencode([
    {
      name      = "aws-provider"
      image     = "${var.image_repo}:${var.image_tag}"
      essential = true
      portMappings = [{ containerPort = var.container_port, protocol = "tcp" }]
      environment = concat([
        { name = "ENV",             value = "test" },
        { name = "PORT",            value = tostring(var.container_port) },
        { name = "LOG_LEVEL",       value = "DEBUG" },
        { name = "AWS_REGION",      value = var.aws_region },
        { name = "DEFAULT_CURRENCY",value = "USD" },
        { name = "DDB_TABLE",       value = var.ddb_table_name },
        { name = "TENANTS_TABLE",   value = var.ddb_table_name },
        { name = "PROVIDER_ACCOUNT_ID", value = data.aws_caller_identity.current.account_id },
        { name = "PROVIDER_ROLE_NAME", value = "CloudCapitalProviderRole" },
        { name = "JWT_JWKS_URL",    value = var.jwt_jwks_url },
        { name = "JWT_AUDIENCE",    value = var.jwt_audience },
        { name = "JWT_ISSUER",      value = var.jwt_issuer },
        { name = "DEBUG_MODE",      value = "true" },
        { name = "STRUCTURED_LOGGING", value = "true" },
        { name = "TENANTS_TABLE_NAME", value = var.ddb_table_name },
        { name = "TENANTS_PK_ATTR", value = "PK" },
        { name = "TENANTS_SK_ATTR", value = "SK" }
      ], var.customer_role_arn != "" ? [{ name = "CUSTOMER_ROLE_ARN", value = var.customer_role_arn }] : [])
      logConfiguration = {
        logDriver = "awslogs",
        options = {
          awslogs-group         = aws_cloudwatch_log_group.this.name,
          awslogs-region        = var.aws_region,
          awslogs-stream-prefix = "ecs"
        }
      }
    }
  ])
}

# ECS Services (stable & canary)
resource "aws_ecs_service" "stable" {
  name            = "${var.name_prefix}-stable"
  cluster         = aws_ecs_cluster.this.arn
  task_definition = aws_ecs_task_definition.td.arn
  desired_count   = var.desired_count_stable
  launch_type     = "FARGATE"

  network_configuration {
    subnets         = var.subnet_ids
    security_groups = [aws_security_group.svc_sg.id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = data.terraform_remote_state.bff.outputs.provider_stable_target_group_arn
    container_name   = "aws-provider"
    container_port   = var.container_port
  }

  lifecycle { ignore_changes = [desired_count] }
}

resource "aws_ecs_service" "canary" {
  name            = "${var.name_prefix}-canary"
  cluster         = aws_ecs_cluster.this.arn
  task_definition = aws_ecs_task_definition.td.arn
  desired_count   = var.desired_count_canary
  launch_type     = "FARGATE"

  network_configuration {
    subnets         = var.subnet_ids
    security_groups = [aws_security_group.svc_sg.id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = data.terraform_remote_state.bff.outputs.provider_canary_target_group_arn
    container_name   = "aws-provider"
    container_port   = var.container_port
  }

  lifecycle { ignore_changes = [desired_count] }
}
