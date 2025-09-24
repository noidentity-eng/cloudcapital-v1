# AWS Provider Debug Deployment Guide

## 🚀 **Complete Deployment with Debug Logging**

This guide walks you through deploying the AWS provider service with comprehensive debug logging enabled to troubleshoot the AssumeRole error.

## 📋 **Prerequisites**

- AWS CLI configured with `cloudcapital-test` profile
- Docker installed and running
- Terraform installed
- Access to ECR repository: `874962954977.dkr.ecr.us-east-1.amazonaws.com/aws-provider-test`

## 🔧 **What's Been Configured**

### **1. Debug Logging Enabled**

- `LOG_LEVEL=DEBUG` in ECS task definition
- `STRUCTURED_LOGGING=true` for JSON log format
- `DEBUG_MODE=true` for debug endpoints

### **2. Enhanced Logging Added**

- **AssumeRole Operations**: Full parameter logging, error details
- **DynamoDB Operations**: Query parameters, response details
- **AWS Service Calls**: API parameters, responses, errors
- **Tenant Resolution**: Complete flow logging

### **3. New Docker Image**

- Tag: `v0.1.20-debug`
- Includes all debug logging enhancements
- Ready for ECR deployment

## 🚀 **Deployment Steps**

### **Option 1: Automated Deployment (Recommended)**

```bash
cd apps/aws-provider
./deploy-debug.sh
```

This script will:

1. Build the Docker image with debug logging
2. Push to ECR
3. Deploy infrastructure with Terraform
4. Verify the deployment

### **Option 2: Manual Deployment**

#### **Step 1: Build and Push Docker Image**

```bash
cd apps/aws-provider

# Build the image
docker build -t aws-provider-test:v0.1.20-debug .

# Login to ECR
aws ecr get-login-password --region us-east-1 --profile cloudcapital-test | \
    docker login --username AWS --password-stdin 874962954977.dkr.ecr.us-east-1.amazonaws.com

# Tag and push
docker tag aws-provider-test:v0.1.20-debug 874962954977.dkr.ecr.us-east-1.amazonaws.com/aws-provider-test:v0.1.20-debug
docker push 874962954977.dkr.ecr.us-east-1.amazonaws.com/aws-provider-test:v0.1.20-debug
```

#### **Step 2: Deploy Infrastructure**

```bash
cd ../../infra/terraform/environments/test/aws-provider

# Initialize Terraform (if needed)
terraform init

# Plan deployment
terraform plan -var-file="terraform.tfvars" -out=tfplan

# Apply deployment
terraform apply tfplan
```

## 🧪 **Testing the Deployment**

### **Quick Test**

```bash
cd apps/aws-provider
./test-debug-deployment.sh
```

### **Manual Testing**

1. **Health Check:**

   ```bash
   curl http://bff-test-alb-550886224.us-east-1.elb.amazonaws.com/provider/healthz
   ```

2. **Debug Endpoint:**

   ```bash
   curl http://bff-test-alb-550886224.us-east-1.elb.amazonaws.com/provider/_debug/tenant/t_74f844b8-9001-706d-2266-52d5b8883256
   ```

3. **Failing Endpoint (Generates Debug Logs):**
   ```bash
   curl "http://bff-test-alb-550886224.us-east-1.elb.amazonaws.com/provider/overview/basic?tenant_id=t_74f844b8-9001-706d-2266-52d5b8883256"
   ```

## 📊 **Analyzing Debug Logs**

### **Option 1: Automated Log Analysis**

```bash
cd apps/aws-provider
./analyze-debug-logs.sh
```

### **Option 2: Manual Log Analysis**

#### **Get Recent Logs**

```bash
aws logs filter-log-events \
    --log-group-name "/aws/ecs/aws-provider-test" \
    --start-time $(date -d '10 minutes ago' +%s)000 \
    --profile cloudcapital-test \
    --region us-east-1
```

#### **Get Tenant-Specific Logs**

```bash
aws logs filter-log-events \
    --log-group-name "/aws/ecs/aws-provider-test" \
    --start-time $(date -d '1 hour ago' +%s)000 \
    --filter-pattern '{ $.tenant_id = "t_74f844b8-9001-706d-2266-52d5b8883256" }' \
    --profile cloudcapital-test \
    --region us-east-1
```

#### **Get AssumeRole Errors**

```bash
aws logs filter-log-events \
    --log-group-name "/aws/ecs/aws-provider-test" \
    --start-time $(date -d '1 hour ago' +%s)000 \
    --filter-pattern '{ $.event = "AssumeRole failed" }' \
    --profile cloudcapital-test \
    --region us-east-1
```

#### **Follow Logs in Real-Time**

```bash
aws logs tail "/aws/ecs/aws-provider-test" --follow --profile cloudcapital-test --region us-east-1
```

## 🔍 **What to Look For in Debug Logs**

### **1. Tenant Configuration Retrieval**

Look for logs like:

```json
{
  "event": "Getting tenant config",
  "tenant_id": "t_74f844b8-9001-706d-2266-52d5b8883256",
  "table_name": "cloudcapital-core-test"
}
```

### **2. AssumeRole Parameters**

Look for logs like:

```json
{
  "event": "Calling STS AssumeRole",
  "sts_parameters": {
    "RoleArn": "arn:aws:iam::941377115419:role/CloudCapitalMonitoredRole",
    "RoleSessionName": "cloudcapital-provider",
    "ExternalId": "cc-ext-12345-abcdef",
    "DurationSeconds": 3600
  }
}
```

### **3. Error Details**

Look for logs like:

```json
{
  "event": "AssumeRole failed",
  "error_code": "AccessDenied",
  "error_message": "User: arn:aws:sts::874962954977:assumed-role/aws-provider-test-task-role/8535b7a3b886491d9d6a8ecd7dfbad6d is not authorized to perform: sts:AssumeRole on resource: arn:aws:iam::941377115419:role/CloudCapitalMonitoredRole",
  "full_error_response": {...}
}
```

## 🛠️ **Troubleshooting Common Issues**

### **1. ECR Push Fails**

```bash
# Re-authenticate with ECR
aws ecr get-login-password --region us-east-1 --profile cloudcapital-test | \
    docker login --username AWS --password-stdin 874962954977.dkr.ecr.us-east-1.amazonaws.com
```

### **2. Terraform Apply Fails**

```bash
# Check Terraform state
terraform show

# Re-initialize if needed
terraform init -upgrade
```

### **3. ECS Service Not Starting**

```bash
# Check ECS service status
aws ecs describe-services \
    --cluster cc-ecs-test \
    --services aws-provider-test-stable \
    --profile cloudcapital-test \
    --region us-east-1
```

### **4. No Logs Appearing**

```bash
# Check if log group exists
aws logs describe-log-groups \
    --log-group-name-prefix "/aws/ecs/aws-provider-test" \
    --profile cloudcapital-test \
    --region us-east-1
```

## 📈 **Monitoring and Alerts**

### **CloudWatch Dashboard**

- Navigate to CloudWatch Console
- View logs: `/aws/ecs/aws-provider-test`
- Set up filters for specific tenant or error types

### **Key Metrics to Monitor**

- ECS service health
- Log volume and error rates
- AssumeRole success/failure rates
- DynamoDB query performance

## 🔄 **Rollback Plan**

If issues occur, rollback to previous version:

```bash
# Update terraform.tfvars
image_tag = "v0.1.19"

# Apply rollback
cd ../../infra/terraform/environments/test/aws-provider
terraform apply -var-file="terraform.tfvars"
```

## 📝 **Next Steps After Deployment**

1. **Test the failing endpoint** to generate debug logs
2. **Analyze the logs** to identify the root cause
3. **Check the trust policy** on the target role
4. **Verify External ID** matches between DynamoDB and trust policy
5. **Confirm Role ARN** is correct

The debug logs will provide all the information needed to resolve the AssumeRole error!
