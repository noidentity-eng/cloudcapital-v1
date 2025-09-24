#!/bin/bash
set -e

echo "🚀 AWS Provider Debug Deployment Script"
echo "======================================"

# Configuration
AWS_PROFILE="cloudcapital-test"
AWS_REGION="us-east-1"
ECR_REGISTRY="874962954977.dkr.ecr.us-east-1.amazonaws.com"
IMAGE_NAME="aws-provider-test"
TAG="v0.1.20-debug"
FULL_IMAGE="${ECR_REGISTRY}/${IMAGE_NAME}:${TAG}"

echo "📋 Deployment Configuration:"
echo "  AWS Profile: ${AWS_PROFILE}"
echo "  AWS Region: ${AWS_REGION}"
echo "  ECR Registry: ${ECR_REGISTRY}"
echo "  Image: ${FULL_IMAGE}"
echo ""

# Step 1: Build Docker Image
echo "🔨 Step 1: Building Docker image..."
docker build -t ${IMAGE_NAME}:${TAG} .
echo "✅ Docker image built successfully"
echo ""

# Step 2: Login to ECR
echo "🔐 Step 2: Logging into ECR..."
aws ecr get-login-password --region ${AWS_REGION} --profile ${AWS_PROFILE} | \
    docker login --username AWS --password-stdin ${ECR_REGISTRY}
echo "✅ ECR login successful"
echo ""

# Step 3: Tag and Push Image
echo "📤 Step 3: Tagging and pushing image..."
docker tag ${IMAGE_NAME}:${TAG} ${FULL_IMAGE}
docker push ${FULL_IMAGE}
echo "✅ Image pushed successfully to ECR"
echo ""

# Step 4: Deploy Infrastructure
echo "🏗️  Step 4: Deploying infrastructure with Terraform..."
cd ../../infra/terraform/environments/test/aws-provider

# Initialize Terraform if needed
if [ ! -d ".terraform" ]; then
    echo "Initializing Terraform..."
    terraform init
fi

# Plan the deployment
echo "Planning Terraform deployment..."
terraform plan -var-file="terraform.tfvars" -out=tfplan

# Apply the deployment
echo "Applying Terraform deployment..."
terraform apply tfplan

echo "✅ Infrastructure deployment completed"
echo ""

# Step 5: Verify Deployment
echo "🔍 Step 5: Verifying deployment..."

# Get the ALB URL
ALB_URL=$(terraform output -raw alb_url 2>/dev/null || echo "http://bff-test-alb-550886224.us-east-1.elb.amazonaws.com")

echo "📊 Deployment Summary:"
echo "  Image: ${FULL_IMAGE}"
echo "  ALB URL: ${ALB_URL}"
echo "  Health Check: ${ALB_URL}/provider/healthz"
echo "  Debug Endpoint: ${ALB_URL}/provider/_debug/tenant/t_74f844b8-9001-706d-2266-52d5b8883256"
echo ""

# Test health endpoint
echo "🏥 Testing health endpoint..."
if curl -f -s "${ALB_URL}/provider/healthz" > /dev/null; then
    echo "✅ Health check passed"
else
    echo "❌ Health check failed"
    exit 1
fi

echo ""
echo "🎉 Deployment completed successfully!"
echo ""
echo "📝 Next Steps:"
echo "1. Check CloudWatch logs for debug output:"
echo "   aws logs tail /aws/ecs/aws-provider-test --follow --profile ${AWS_PROFILE}"
echo ""
echo "2. Test the failing endpoint:"
echo "   curl '${ALB_URL}/provider/overview/basic?tenant_id=t_74f844b8-9001-706d-2266-52d5b8883256'"
echo ""
echo "3. View debug logs in CloudWatch:"
echo "   https://console.aws.amazon.com/cloudwatch/home?region=${AWS_REGION}#logsV2:log-groups/log-group/\$252Faws\$252Fecs\$252Faws-provider-test"
echo ""
echo "🔍 Debug logging is now enabled with LOG_LEVEL=DEBUG"
