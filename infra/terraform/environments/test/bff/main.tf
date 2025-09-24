locals { log_group = "/ecs/bff-test" }

# SSM Parameter data source
data "aws_ssm_parameter" "jwt_key" {
  name = var.jwt_private_key_ssm_param_name
}

resource "aws_cloudwatch_log_group" "this" {
  name              = local.log_group
  retention_in_days = 14
}

resource "aws_ecr_repository" "repo" {
  name = "bff-test"
  image_tag_mutability = "MUTABLE"
  image_scanning_configuration { scan_on_push = true }
}

# SGs
resource "aws_security_group" "alb_sg" {
  name        = "bff-test-alb-sg"
  description = "Public ALB"
  vpc_id      = var.vpc_id
  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
resource "aws_security_group" "svc_sg" {
  name        = "bff-test-svc-sg"
  description = "BFF service"
  vpc_id      = var.vpc_id
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
resource "aws_vpc_security_group_ingress_rule" "svc_from_alb" {
  security_group_id = aws_security_group.svc_sg.id
  referenced_security_group_id = aws_security_group.alb_sg.id
  from_port = var.container_port
  to_port   = var.container_port
  ip_protocol = "tcp"
}

# Public ALB
resource "aws_lb" "alb" {
  name               = "bff-test-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb_sg.id]
  subnets            = var.subnet_ids
}

resource "aws_lb_target_group" "stable" {
  name        = "bff-test-stable-tg"
  port        = var.container_port
  protocol    = "HTTP"
  vpc_id      = var.vpc_id
  target_type = "ip"
  health_check {
    path                = "/healthz"
    matcher             = "200-399"
    interval            = 30
    healthy_threshold   = 2
    unhealthy_threshold = 2
  }
}
resource "aws_lb_target_group" "canary" {
  name        = "bff-test-canary-tg"
  port        = var.container_port
  protocol    = "HTTP"
  vpc_id      = var.vpc_id
  target_type = "ip"
  health_check {
    path                = "/healthz"
    matcher             = "200-399"
    interval            = 30
    healthy_threshold   = 2
    unhealthy_threshold = 2
  }
}

# AWS Provider stable target group for path-based routing
resource "aws_lb_target_group" "provider_stable" {
  name        = "aws-provider-test-stable-tg"
  port        = 8080  # AWS provider port
  protocol    = "HTTP"
  vpc_id      = var.vpc_id
  target_type = "ip"
  health_check {
    path                = "/provider/healthz"
    matcher             = "200-399"
    interval            = 30
    healthy_threshold   = 2
    unhealthy_threshold = 2
  }
  tags = {
    Service = "aws-provider"
    Environment = "test"
    Type = "stable"
  }
}

# AWS Provider canary target group for path-based routing
resource "aws_lb_target_group" "provider_canary" {
  name        = "aws-provider-test-canary-tg"
  port        = 8080  # AWS provider port
  protocol    = "HTTP"
  vpc_id      = var.vpc_id
  target_type = "ip"
  health_check {
    path                = "/provider/healthz"
    matcher             = "200-399"
    interval            = 30
    healthy_threshold   = 2
    unhealthy_threshold = 2
  }
  tags = {
    Service = "aws-provider"
    Environment = "test"
    Type = "canary"
  }
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.alb.arn
  port = 80
  protocol = "HTTP"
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
    }
  }
}

# Path-based routing rule for provider with weighted routing
resource "aws_lb_listener_rule" "provider_path" {
  listener_arn = aws_lb_listener.http.arn
  priority     = 100

  action {
    type = "forward"
    forward {
      target_group {
        arn    = aws_lb_target_group.provider_stable.arn
        weight = 100  # Default to stable, can be adjusted via terraform.tfvars
      }
      target_group {
        arn    = aws_lb_target_group.provider_canary.arn
        weight = 0    # Default to 0, can be adjusted via terraform.tfvars
      }
      stickiness {
        enabled  = false
        duration = 1
      }
    }
  }

  condition {
    path_pattern {
      values = ["/provider/*"]
    }
  }
}

# IAM roles
data "aws_iam_policy_document" "exec_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}
resource "aws_iam_role" "exec" {
  name = "bff-test-exec-role"
  assume_role_policy = data.aws_iam_policy_document.exec_assume.json
}
resource "aws_iam_role_policy_attachment" "exec_attach" {
  role = aws_iam_role.exec.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

# SSM Policy for JWT key access
resource "aws_iam_policy" "ssm_policy" {
  name = "bff-test-ssm-policy"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "ssm:GetParameter",
          "ssm:GetParameters"
        ]
        Resource = data.aws_ssm_parameter.jwt_key.arn
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "exec_ssm_attach" {
  role = aws_iam_role.exec.name
  policy_arn = aws_iam_policy.ssm_policy.arn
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
data "aws_dynamodb_table" "core" {
  name = var.ddb_table_name
}
data "aws_iam_policy_document" "task" {
  statement {
    sid = "Ddb"
    actions = ["dynamodb:GetItem","dynamodb:Query","dynamodb:PutItem","dynamodb:UpdateItem"]
    resources = [ data.aws_dynamodb_table.core.arn, "${data.aws_dynamodb_table.core.arn}/index/*" ]
  }
}
resource "aws_iam_role" "task" {
  name = "bff-test-task-role"
  assume_role_policy = data.aws_iam_policy_document.task_assume.json
}
resource "aws_iam_policy" "task" {
  name = "bff-test-task-policy"
  policy = data.aws_iam_policy_document.task.json
}
resource "aws_iam_role_policy_attachment" "task_attach" {
  role = aws_iam_role.task.name
  policy_arn = aws_iam_policy.task.arn
}

# ECS Task Definition (ARM64, Redis sidecar)
resource "aws_ecs_task_definition" "td" {
  family                   = "bff-test"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu    = "1024"
  memory = "2048"
  execution_role_arn = aws_iam_role.exec.arn
  task_role_arn      = aws_iam_role.task.arn

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "ARM64"
  }

  container_definitions = jsonencode([
    {
      "name": "bff",
      "image": "${var.image_repo}:${var.image_tag}",
      "essential": true,
      "portMappings": [{"containerPort": var.container_port, "protocol": "tcp"}],
      "environment": [
        {"name":"ENV","value":"test"},
        {"name":"PORT","value":tostring(var.container_port)},
        {"name":"AWS_REGION","value":"${var.aws_region}"},
        {"name":"DDB_TABLE","value":"${var.ddb_table_name}"},
        {"name":"AWS_PROVIDER_URL","value":"${var.aws_provider_url}"},
        {"name":"COGNITO_REGION","value":"${var.cognito_region}"},
        {"name":"COGNITO_USER_POOL_ID","value":"${var.cognito_user_pool_id}"},
        {"name":"COGNITO_APP_CLIENT_ID","value":"${var.cognito_app_client_id}"},
        {"name":"COGNITO_AUDIENCE","value":"${var.cognito_app_client_id}"},
        {"name":"AUTH_REQUIRED","value":"false"},
        {"name":"REDIS_URL","value":"redis://localhost:6379"},
        {"name":"JWT_KID","value":"${var.jwt_kid}"},
        {"name":"JWT_ISS","value":"${var.jwt_iss}"},
        {"name":"PROVIDER_BASE_URL","value":"http://bff-test-alb-550886224.us-east-1.elb.amazonaws.com/provider"},
        {"name":"PROVIDER_HOST_HEADER","value":"bff.test.cloudcapital.io"},
        {"name":"EVENTBRIDGE_BUS_ARN","value":"arn:aws:events:us-east-1:874962954977:event-bus/cloudcapital-test-event-bus"}
      ],
      "secrets": [
        {
          "name": "JWT_PRIVATE_KEY_PEM_BASE64",
          "valueFrom": data.aws_ssm_parameter.jwt_key.arn
        }
      ],
      "logConfiguration":{
        "logDriver":"awslogs",
        "options":{
          "awslogs-group": "${local.log_group}",
          "awslogs-region": "${var.aws_region}",
          "awslogs-stream-prefix":"ecs"
        }
      },
      "dependsOn":[{"containerName":"redis","condition":"START"}]
    },
    {
      "name":"redis",
      "image":"redis:7-alpine",
      "essential": true,
      "command": ["redis-server","--maxmemory","1gb","--maxmemory-policy","allkeys-lru","--save","''"],
      "healthCheck":{"command":["CMD","redis-cli","ping"],"interval":30,"timeout":5,"retries":3}
    }
  ])
}

# Use existing cluster
data "aws_ecs_cluster" "cluster" { cluster_name = var.ecs_cluster_name }

resource "aws_ecs_service" "stable" {
  name            = "bff-test-stable"
  cluster         = data.aws_ecs_cluster.cluster.arn
  task_definition = aws_ecs_task_definition.td.arn
  desired_count   = var.desired_count_stable
  launch_type     = "FARGATE"
  network_configuration {
    subnets = var.subnet_ids
    security_groups = [aws_security_group.svc_sg.id]
    assign_public_ip = true
  }
  load_balancer {
    target_group_arn = aws_lb_target_group.stable.arn
    container_name   = "bff"
    container_port   = var.container_port
  }
  lifecycle { ignore_changes = [desired_count] }
}

resource "aws_ecs_service" "canary" {
  name            = "bff-test-canary"
  cluster         = data.aws_ecs_cluster.cluster.arn
  task_definition = aws_ecs_task_definition.td.arn
  desired_count   = var.desired_count_canary
  launch_type     = "FARGATE"
  network_configuration {
    subnets = var.subnet_ids
    security_groups = [aws_security_group.svc_sg.id]
    assign_public_ip = true
  }
  load_balancer {
    target_group_arn = aws_lb_target_group.canary.arn
    container_name   = "bff"
    container_port   = var.container_port
  }
  lifecycle { ignore_changes = [desired_count] }
}