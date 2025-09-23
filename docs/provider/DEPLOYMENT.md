# AWS Provider Deployment Guide

## Container Build & Registry

### Multi-Architecture Build

```bash
# Build ARM64 image for ECS Fargate
docker buildx build --platform linux/arm64 \
  -t cloudcapital-aws-provider:latest \
  -f apps/aws-provider/Dockerfile \
  apps/aws-provider/

# Push to ECR
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin \
  123456789012.dkr.ecr.us-east-1.amazonaws.com

docker tag cloudcapital-aws-provider:latest \
  123456789012.dkr.ecr.us-east-1.amazonaws.com/cloudcapital-aws-provider-test:latest

docker push 123456789012.dkr.ecr.us-east-1.amazonaws.com/cloudcapital-aws-provider-test:latest
```

### ECR Repository

- **Name**: `cloudcapital-aws-provider-test`
- **Region**: `us-east-1`
- **Image Scanning**: Enabled on push
- **Lifecycle**: 30-day retention for untagged images

## ECS Fargate Configuration

### Task Definition

```json
{
  "family": "cloudcapital-aws-provider-test",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "512",
  "memory": "1024",
  "runtimePlatform": {
    "operatingSystemFamily": "LINUX",
    "cpuArchitecture": "ARM64"
  },
  "executionRoleArn": "arn:aws:iam::123456789012:role/ecsTaskExecutionRole",
  "taskRoleArn": "arn:aws:iam::123456789012:role/cloudcapital-aws-provider-task-role"
}
```

### Container Configuration

- **Image**: `123456789012.dkr.ecr.us-east-1.amazonaws.com/cloudcapital-aws-provider-test:latest`
- **Port**: `8080`
- **Health Check**: `GET /healthz` every 30 seconds
- **Logging**: CloudWatch Logs with structured JSON

### Scaling Configuration

- **Min Capacity**: 1 task
- **Max Capacity**: 10 tasks
- **Target CPU**: 70%
- **Target Memory**: 80%
- **Scale Out Cooldown**: 300 seconds
- **Scale In Cooldown**: 600 seconds

## Networking

### VPC Configuration

- **Subnets**: Private subnets only (no public IPs)
- **Security Groups**:
  - Inbound: Port 8080 from ALB security group
  - Outbound: All traffic to 0.0.0.0/0
- **NAT Gateway**: Required for outbound internet access

### Load Balancer

- **Type**: Internal Application Load Balancer
- **Scheme**: Internal (not internet-facing)
- **Target Groups**:
  - Stable: 90% traffic
  - Canary: 10% traffic
- **Health Checks**:
  - Path: `/healthz`
  - Interval: 30 seconds
  - Timeout: 5 seconds
  - Healthy Threshold: 2
  - Unhealthy Threshold: 3

## Environment Variables

### Required Configuration

```bash
# Environment
ENV=test
PORT=8080
LOG_LEVEL=INFO
AWS_REGION=us-east-1

# DynamoDB Tables
DDB_TABLE_TENANTS=cloudcapital-core-test
DDB_TABLE_CACHED_COST=cloudcapital-cached-cost-test

# Cache TTLs (seconds)
CACHE_TTL_BASIC=900
CACHE_TTL_MONTHLY=1800
CACHE_TTL_DAILY=900
CACHE_TTL_NOTIFS=300

# Kill Switch Flags
ENABLE_COST_EXPLORER=true
ENABLE_CACHING=true
ENABLE_MULTI_TENANT=true
```

### Optional Configuration

```bash
# Single-tenant dev mode
CUSTOMER_ROLE_ARN=arn:aws:iam::123456789012:role/cloudcapital-customer-role

# Data source configuration
DATASOURCE_MONTHLY=CE
DATASOURCE_DAILY=CE

# Athena configuration (future)
ATHENA_DATABASE=cloudcapital_cur
ATHENA_TABLE=cost_and_usage
ATHENA_WORKGROUP=primary
ATHENA_OUTPUT_S3_URI=s3://cloudcapital-athena-results/
```

## IAM Roles & Policies

### Task Role

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:UpdateItem",
        "dynamodb:Query"
      ],
      "Resource": [
        "arn:aws:dynamodb:us-east-1:123456789012:table/cloudcapital-core-test",
        "arn:aws:dynamodb:us-east-1:123456789012:table/cloudcapital-cached-cost-test"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["sts:AssumeRole"],
      "Resource": "arn:aws:iam::*:role/cloudcapital-tenant-*"
    },
    {
      "Effect": "Allow",
      "Action": ["ce:GetCostAndUsage", "ce:GetCostForecast"],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:us-east-1:123456789012:log-group:/ecs/cloudcapital-aws-provider-test*"
    }
  ]
}
```

### Execution Role

- **Policy**: `arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy`
- **Additional**: ECR image pull permissions

## Monitoring & Logging

### CloudWatch Logs

- **Log Group**: `/ecs/cloudcapital-aws-provider-test`
- **Retention**: 14 days
- **Format**: Structured JSON
- **Stream Prefix**: `ecs`

### CloudWatch Metrics

- **Custom Metrics**:
  - `Provider.RequestCount` (per tenant)
  - `Provider.RequestLatency` (p50, p95, p99)
  - `Provider.ErrorRate` (4xx, 5xx)
  - `Provider.CacheHitRate`
  - `Provider.TenantSessionCount`

### Alarms

- **High Error Rate**: >1% 5xx errors for 5 minutes
- **High Latency**: p95 > 1000ms for 5 minutes
- **Low Cache Hit Rate**: <80% for 10 minutes
- **Task Health**: Unhealthy task count > 0

## Deployment Process

### Blue-Green Deployment

1. **Build**: Create new ARM64 image
2. **Push**: Upload to ECR
3. **Update**: Create new task definition
4. **Deploy**: Update ECS service with new task definition
5. **Verify**: Health checks and smoke tests
6. **Traffic**: Gradually shift traffic from stable to canary

### Rollback Strategy

- **Automatic**: Health check failures trigger rollback
- **Manual**: Revert to previous task definition
- **Time**: 5-minute rollback window for manual intervention

### Smoke Tests

```bash
# Health check
curl -f http://internal-alb-dns/healthz

# Basic endpoint
curl -H "X-Tenant-Id: test-tenant" \
  http://internal-alb-dns/overview/basic

# Verify response time < 600ms
curl -w "@curl-format.txt" \
  -H "X-Tenant-Id: test-tenant" \
  http://internal-alb-dns/overview/basic
```

## Security Considerations

### Network Security

- **Private Subnets**: No public internet access
- **Security Groups**: Least privilege access
- **VPC Endpoints**: For DynamoDB and ECR access

### Data Security

- **Encryption**: All data encrypted in transit and at rest
- **Secrets**: AWS Secrets Manager for sensitive configuration
- **Audit**: CloudTrail for all API calls

### Access Control

- **IAM**: Least privilege task role
- **STS**: Temporary credentials for cross-account access
- **ExternalId**: Per-tenant unique identifiers
