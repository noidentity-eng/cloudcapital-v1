# ECR Repository
resource "aws_ecr_repository" "bff" {
  name                 = var.project_name
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  tags = var.tags
}

# CloudWatch Log Group
resource "aws_cloudwatch_log_group" "bff" {
  name              = "/ecs/${var.project_name}"
  retention_in_days = 14
  tags              = var.tags
}

# IAM Role for ECS Task Execution
resource "aws_iam_role" "exec_role" {
  name = "${var.project_name}-exec-role"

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

resource "aws_iam_role_policy_attachment" "exec_ecr" {
  role       = aws_iam_role.exec_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role_policy_attachment" "exec_ssm" {
  role       = aws_iam_role.exec_role.name
  policy_arn = aws_iam_policy.ssm_policy.arn
}

# IAM Role for ECS Task
resource "aws_iam_role" "task_role" {
  name = "${var.project_name}-task-role"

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

# SSM Parameter data source
data "aws_ssm_parameter" "jwt_key" {
  name = var.jwt_private_key_ssm_param_name
}

# IAM Policy for SSM Parameter access
resource "aws_iam_policy" "ssm_policy" {
  name = "${var.project_name}-ssm-policy"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "SSMReadJWTKey"
        Effect = "Allow"
        Action = [
          "ssm:GetParameter",
          "ssm:GetParameters",
          "ssm:GetParameterHistory"
        ]
        Resource = data.aws_ssm_parameter.jwt_key.arn
      },
      {
        Sid    = "KMSDecryptIfNeeded"
        Effect = "Allow"
        Action = ["kms:Decrypt"]
        Resource = "*"
        Condition = {
          "StringEquals" = {
            "kms:EncryptionContext:AWSSSMParameterStoreParameterName" = var.jwt_private_key_ssm_param_name
          }
        }
      }
    ]
  })

  tags = var.tags
}

resource "aws_iam_role_policy_attachment" "task_ssm" {
  role       = aws_iam_role.task_role.name
  policy_arn = aws_iam_policy.ssm_policy.arn
}

# Security Group for ALB
resource "aws_security_group" "alb_sg" {
  name        = "${var.project_name}-alb-sg"
  description = "Security group for BFF ALB"
  vpc_id      = var.vpc_id

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = var.tags
}

# Security Group for ECS Service
resource "aws_security_group" "svc_sg" {
  name        = "${var.project_name}-svc-sg"
  description = "Security group for BFF ECS service"
  vpc_id      = var.vpc_id

  ingress {
    from_port       = var.container_port
    to_port         = var.container_port
    protocol        = "tcp"
    security_groups = [aws_security_group.alb_sg.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = var.tags
}

# Application Load Balancer
resource "aws_lb" "bff_alb" {
  name               = var.project_name
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb_sg.id]
  subnets            = var.public_subnet_ids

  enable_deletion_protection = false

  tags = var.tags
}

# Target Group
resource "aws_lb_target_group" "bff_tg" {
  name        = "${var.project_name}-tg"
  port        = var.container_port
  protocol    = "HTTP"
  vpc_id      = var.vpc_id
  target_type = "ip"

  health_check {
    enabled             = true
    healthy_threshold   = 2
    unhealthy_threshold = 2
    timeout             = 5
    interval            = 30
    path                = "/healthz"
    matcher             = "200"
    port                = "traffic-port"
    protocol            = "HTTP"
  }

  tags = var.tags
}

# ALB Listener (HTTP)
resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.bff_alb.arn
  port              = "80"
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.bff_tg.arn
  }

  tags = var.tags
}

# ALB Listener (HTTPS) - only if ACM cert provided
resource "aws_lb_listener" "https" {
  count             = var.acm_cert_arn != null ? 1 : 0
  load_balancer_arn = aws_lb.bff_alb.arn
  port              = "443"
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS-1-2-2017-01"
  certificate_arn   = var.acm_cert_arn

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.bff_tg.arn
  }

  tags = var.tags
}

# ECS Task Definition
resource "aws_ecs_task_definition" "bff" {
  family                   = var.project_name
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = 512
  memory                   = 1024
  execution_role_arn       = aws_iam_role.exec_role.arn
  task_role_arn            = aws_iam_role.task_role.arn

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "ARM64"
  }

  container_definitions = jsonencode([
    {
      name  = "bff"
      image = "${aws_ecr_repository.bff.repository_url}:${var.image_tag}"
      portMappings = [
        {
          containerPort = var.container_port
          protocol      = "tcp"
        }
      ]
      environment = [
        {
          name  = "PROVIDER_BASE_URL"
          value = var.provider_base_url
        },
        {
          name  = "PROVIDER_AUD"
          value = var.provider_aud
        },
        {
          name  = "JWT_ISS"
          value = var.jwt_iss
        },
        {
          name  = "JWT_KID"
          value = var.jwt_kid
        },
        {
          name  = "COGNITO_REGION"
          value = var.cognito_region
        },
        {
          name  = "COGNITO_USER_POOL_ID"
          value = var.cognito_user_pool_id
        },
        {
          name  = "COGNITO_AUDIENCE"
          value = var.cognito_audience
        },
        {
          name  = "AUTH_REQUIRED"
          value = "false"
        },
        {
          name  = "PROVIDER_TIMEOUT_MS"
          value = "350"
        },
        {
          name  = "BFF_ENV"
          value = "test"
        },
        {
          name  = "LOG_LEVEL"
          value = "INFO"
        }
      ]
      secrets = [
        {
          name      = "JWT_PRIVATE_KEY_PEM_BASE64"
          valueFrom = data.aws_ssm_parameter.jwt_key.arn
        }
      ]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.bff.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "ecs"
        }
      }
      essential = true
    }
  ])

  tags = var.tags
}

# ECS Service
resource "aws_ecs_service" "bff" {
  name            = var.project_name
  cluster         = var.cluster_name
  task_definition = aws_ecs_task_definition.bff.arn
  desired_count   = var.desired_count
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = var.private_subnet_ids
    security_groups  = [aws_security_group.svc_sg.id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.bff_tg.arn
    container_name   = "bff"
    container_port   = var.container_port
  }

  depends_on = [aws_lb_listener.http]

  tags = var.tags
}
