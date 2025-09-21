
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

# Security groups
resource "aws_security_group" "alb_sg" {
  name        = "${var.name_prefix}-alb-sg"
  description = "Internal ALB SG"
  vpc_id      = var.vpc_id

  egress {
    cidr_blocks = ["0.0.0.0/0"]
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
  }
}

# Allow HTTP from VPC CIDR only (internal)
resource "aws_vpc_security_group_ingress_rule" "alb_http_from_vpc" {
  security_group_id = aws_security_group.alb_sg.id
  cidr_ipv4         = data.aws_vpc.vpc.cidr_block
  from_port         = 80
  to_port           = 80
  ip_protocol       = "tcp"
}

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
  referenced_security_group_id = aws_security_group.alb_sg.id
  from_port         = var.container_port
  to_port           = var.container_port
  ip_protocol       = "tcp"
}

# Internal ALB
resource "aws_lb" "alb" {
  name               = "${var.name_prefix}-alb"
  internal           = true
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb_sg.id]
  subnets            = var.subnet_ids
}

# Target Groups (HTTP)
resource "aws_lb_target_group" "stable" {
  name        = "${var.name_prefix}-stable-tg"
  port        = var.container_port
  protocol    = "HTTP"
  vpc_id      = var.vpc_id
  target_type = "ip"
  health_check {
    path                = var.health_check_path
    healthy_threshold   = 2
    unhealthy_threshold = 2
    interval            = 30
    matcher             = "200-399"
  }
}

resource "aws_lb_target_group" "canary" {
  name        = "${var.name_prefix}-canary-tg"
  port        = var.container_port
  protocol    = "HTTP"
  vpc_id      = var.vpc_id
  target_type = "ip"
  health_check {
    path                = var.health_check_path
    healthy_threshold   = 2
    unhealthy_threshold = 2
    interval            = 30
    matcher             = "200-399"
  }
}

# Listener with weighted forward
resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.alb.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type = "forward"
    forward {
      target_group {
        arn    = aws_lb_target_group.stable.arn
        weight = var.alb_canary_weights.stable
      }
      target_group {
        arn    = aws_lb_target_group.canary.arn
        weight = var.alb_canary_weights.canary
      }
      stickiness {
        enabled  = false
        duration = 1
      }
    }
  }
}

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
    sid     = "STSAssume"
    actions = ["sts:AssumeRole"]
    resources = ["*"]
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
resource "aws_iam_role_policy_attachment" "task_attach" {
  role       = aws_iam_role.task_role.name
  policy_arn = aws_iam_policy.task_policy.arn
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
        { name = "LOG_LEVEL",       value = "INFO" },
        { name = "AWS_REGION",      value = var.aws_region },
        { name = "DEFAULT_CURRENCY",value = "USD" },
        { name = "DDB_TABLE",       value = var.ddb_table_name }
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
    target_group_arn = aws_lb_target_group.stable.arn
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
    target_group_arn = aws_lb_target_group.canary.arn
    container_name   = "aws-provider"
    container_port   = var.container_port
  }

  lifecycle { ignore_changes = [desired_count] }
}
