# CloudCapital Deployment Guide

This guide covers deploying the CloudCapital platform to the TEST environment.

## Prerequisites

1. **AWS CLI configured** with `cloudcapital-test` profile
2. **Docker** installed and running
3. **Terraform** 1.0+ installed
4. **Node.js** 18+ for widget development
5. **Rust** toolchain for Tauri widget

## Quick Start

### 1. Bootstrap Test Environment

```bash
# Bootstrap Cognito User Pool and DynamoDB table
make bootstrap
```

This will:

- Create Cognito User Pool with public app client
- Create DynamoDB table
- Update `.env.test` files with real values
- Display the Hosted UI authorize URL for testing

### 2. Deploy Services

```bash
# Deploy AWS Provider
make deploy-aws-provider

# Deploy BFF with canary deployment
make deploy-bff
```

### 3. Build and Deploy Services

```bash
# Build all Docker images
make build

# Push images to ECR
make push

# Deploy with new images
make deploy-aws-provider
make deploy-bff
```

### 4. Build Widget

```bash
# Build macOS .dmg
make build-widget
```

## Detailed Deployment

### Step 1: Bootstrap Environment

The bootstrap script creates the foundational infrastructure:

```bash
./scripts/bootstrap-test-env.sh
```

This creates:

- Cognito User Pool (`cloudcapital-auth-test`)
- Public app client with OAuth configuration
- Hosted UI domain (`cloudcapital-test`)
- DynamoDB table (`cloudcapital-core-test`)
- Updates `.env.test` files with real values

### Step 2: DynamoDB Table

The DynamoDB table stores:

- Tenant information
- User mappings
- Session data
- Entitlements

```bash
cd infra/terraform/environments/test/ddb
terraform init
terraform plan
terraform apply
```

### Step 3: AWS Provider

Deploys the AWS Cost Explorer integration service:

```bash
cd infra/terraform/environments/test/aws-provider
terraform init
terraform plan -var="image_tag=v0.1.0"
terraform apply -var="image_tag=v0.1.0"
```

**Outputs:**

- ALB DNS name for AWS provider
- ECR repository URL

### Step 4: BFF Service

Deploys the Backend for Frontend with:

- Redis sidecar
- ALB with weighted target groups
- Stable and canary ECS services

```bash
cd infra/terraform/environments/test/bff
terraform init
terraform plan -var="image_tag=v0.1.0"
terraform apply -var="image_tag=v0.1.0"
```

**Outputs:**

- ALB DNS name for BFF
- Stable/canary service names

## Configuration

### Environment Variables

Update the following in your deployment:

1. **Cognito Configuration** (in BFF terraform.tfvars):

   ```hcl
   cognito_user_pool_id = "us-east-1_XXXXXXXXX"
   cognito_client_id = "XXXXXXXXXXXXXXXXXXXXXXXXXX"
   ```

2. **AWS Provider URL** (in BFF terraform.tfvars):
   ```hcl
   aws_provider_url = "http://<aws-provider-alb-dns>"
   ```

### Canary Deployment

Adjust traffic weights in BFF terraform.tfvars:

```hcl
# 100% stable, 0% canary (default)
stable_weight = 100
canary_weight = 0

# 90% stable, 10% canary
stable_weight = 90
canary_weight = 10

# 50% stable, 50% canary
stable_weight = 50
canary_weight = 50
```

## Testing

### 1. Test Cognito Setup

```bash
# Test Cognito configuration
./scripts/test-cognito.sh
```

This will verify:

- User Pool exists and is accessible
- App client is public (no secret)
- OAuth flows and scopes are configured
- Callback and logout URLs are correct
- Hosted UI domain is accessible

### 2. Health Checks

```bash
# Check BFF health
curl http://<bff-alb-dns>/healthz

# Check AWS provider health
curl http://<aws-provider-alb-dns>/healthz
```

### 3. Widget Testing

1. Build the widget: `make build-widget`
2. Install the generated .dmg
3. Test Cognito authentication
4. Verify Basic Snapshot data loads

### 4. API Testing

```bash
# Test BFF endpoints (requires valid JWT)
curl -H "Authorization: Bearer <token>" \
     -H "X-Device-Id: <device-id>" \
     http://<bff-alb-dns>/me

curl -H "Authorization: Bearer <token>" \
     -H "X-Device-Id: <device-id>" \
     http://<bff-alb-dns>/overview/basic
```

## Monitoring

### CloudWatch Logs

- BFF logs: `/ecs/cloudcapital-bff-stable-test`
- AWS Provider logs: `/ecs/cloudcapital-aws-provider-test`
- Redis logs: `/ecs/cloudcapital-bff-stable-test` (redis stream)

### Key Metrics

- ECS service health
- ALB target group health
- DynamoDB read/write capacity
- Cost Explorer API calls

## Troubleshooting

### Common Issues

1. **ECS tasks not starting**

   - Check IAM role permissions
   - Verify image exists in ECR
   - Check CloudWatch logs

2. **ALB health checks failing**

   - Verify security group rules
   - Check container port configuration
   - Ensure `/healthz` endpoint responds

3. **DynamoDB access denied**

   - Verify IAM role policies
   - Check table name configuration

4. **Cost Explorer API errors**
   - Verify IAM permissions for CE
   - Check AWS region configuration
   - Ensure billing data is available

### Cleanup

```bash
# Clean up all resources
make clean-all

# Or clean individually
make clean-bff
make clean-aws-provider
make clean-ddb
```

## Security Notes

- No secrets are stored in code
- Use AWS Secrets Manager for production
- Enable VPC endpoints for private communication
- Implement WAF rules for production
- Use HTTPS in production (not implemented in TEST)

## Next Steps

1. Set up Cognito User Pool and Client
2. Configure SES for email notifications
3. Implement proper secret management
4. Add monitoring and alerting
5. Set up CI/CD pipeline
6. Prepare for production deployment
