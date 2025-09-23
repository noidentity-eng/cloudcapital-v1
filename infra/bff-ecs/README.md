# BFF ECS Deployment

This directory contains Terraform configuration for deploying the CloudCapital BFF (Backend for Frontend) service on ECS Fargate with ARM64 architecture.

## Prerequisites

- AWS CLI configured with `cloudcapital-test` profile
- Terraform installed
- Docker with buildx support
- OpenSSL for JWT key generation

## Deployment Steps

### 1. Generate and Store JWT Private Key

```bash
export AWS_PROFILE=cloudcapital-test
export AWS_REGION=us-east-1

# Generate RSA private key
openssl genrsa -out bff_jwt_private.pem 2048

# Base64-encode for transport
base64 -w0 bff_jwt_private.pem > bff_jwt_private.pem.b64

# Store in SSM Parameter Store
export SSM_PARAM_NAME="/cloudcapital/test/bff/JWT_PRIVATE_KEY_PEM_BASE64"
aws ssm put-parameter \
  --name "$SSM_PARAM_NAME" \
  --type "SecureString" \
  --value "$(cat bff_jwt_private.pem.b64)" \
  --overwrite

# Verify
aws ssm get-parameter --name "$SSM_PARAM_NAME" --with-decryption
```

### 2. Build and Push Docker Image

```bash
export AWS_PROFILE=cloudcapital-test
export AWS_REGION=us-east-1

# Get ECR repository URI
ECR_URI=$(aws ecr describe-repositories --repository-names cloudcapital-bff-test \
  --query 'repositories[0].repositoryUri' --output text)

# Build and push ARM64 image with unique tag
TAG=$(./infra/docker/buildx-bff-arm64.sh "$ECR_URI")
echo "Built tag: $TAG"
```

### 3. Deploy with Terraform

```bash
cd infra/bff-ecs
terraform init

# Apply with your specific values and the new image tag
terraform apply \
  -var "image_tag=$TAG" \
  -var 'vpc_id=vpc-xxxxxxxxx' \
  -var 'public_subnet_ids=["subnet-xxxxxxxxx","subnet-yyyyyyyyy"]' \
  -var 'private_subnet_ids=["subnet-zzzzzzzzz","subnet-aaaaaaaaa"]' \
  -var 'provider_base_url=http://internal-aws-provider-test-alb-251308470.us-east-1.elb.amazonaws.com' \
  -var 'jwt_iss=https://bff.cloudcapital.test' \
  -var 'jwt_kid=bff-test-1' \
  -var 'jwt_private_key_ssm_param_name=/cloudcapital/test/bff/JWT_PRIVATE_KEY_PEM_BASE64' \
  -var 'cognito_region=us-east-1' \
  -var 'cognito_user_pool_id=us-east-1_XXXXXXXXX' \
  -var 'cognito_audience=YOUR_APP_CLIENT_ID'
```

### 4. Test Deployment

```bash
# Get ALB DNS name
ALB=$(terraform output -raw alb_dns_name)

# Test health endpoint
curl -s "http://$ALB/healthz"

# Test diagnostic endpoints
curl -s "http://$ALB/diag/build" | jq
curl -s "http://$ALB/diag/config" | jq
```

### 5. E2E Testing

#### Test Mode (AUTH_REQUIRED=false)

```bash
TENANT_ID="test-tenant"
curl -sS -H "x-tenant-id: $TENANT_ID" "http://$ALB/overview/basic" | jq
```

#### Production Mode (AUTH_REQUIRED=true)

```bash
TENANT_ID="your-test-tenant-id"
ID_TOKEN="your-cognito-id-token"

curl -sS \
  -H "Authorization: Bearer $ID_TOKEN" \
  -H "x-tenant-id: $TENANT_ID" \
  "http://$ALB/overview/basic" | jq
```

## Configuration

### Environment Variables

The BFF service requires the following environment variables:

**Provider (Outbound):**

- `PROVIDER_BASE_URL` - Internal AWS Provider ALB URL
- `PROVIDER_AUD` - JWT audience for provider (default: cloudcapital-provider)
- `JWT_ISS` - JWT issuer
- `JWT_KID` - JWT key identifier

**Cognito (Inbound):**

- `COGNITO_REGION` - AWS Cognito region
- `COGNITO_USER_POOL_ID` - Cognito User Pool ID
- `COGNITO_AUDIENCE` - Cognito App Client ID for ID tokens
- `AUTH_REQUIRED` - Require authentication (default: true)

**Secrets:**

- `JWT_PRIVATE_KEY_PEM_BASE64` - Base64 encoded RSA private key (from SSM)

### Security Groups

- **ALB SG**: Allows inbound HTTP/HTTPS from 0.0.0.0/0
- **Service SG**: Allows inbound from ALB SG on container port, egress to 0.0.0.0/0

### IAM Permissions

The ECS task role has permissions to:

- Read SSM parameters for JWT private key
- Decrypt KMS-encrypted SSM parameters (if using custom CMK)

## Troubleshooting

### 401 Unauthorized

- Check `COGNITO_REGION`, `COGNITO_USER_POOL_ID`, `COGNITO_AUDIENCE`
- Verify token is an ID token (`token_use=id`)
- Ensure `iss` and `aud` claims match configuration

### 502/504 Gateway Error

- Verify BFF security group egress can reach Provider ALB
- Check Provider health endpoint is responding
- Review BFF container logs for startup errors

### SSM Parameter Access

- Ensure task role has `ssm:GetParameter` permission
- Verify parameter name matches `jwt_private_key_ssm_param_name`
- Check KMS decrypt permissions if using custom CMK

### Container Startup Failures

- Check CloudWatch logs for error messages
- Verify all required environment variables are set
- Ensure JWT private key is valid base64-encoded PEM
