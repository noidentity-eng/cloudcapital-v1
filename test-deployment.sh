#!/bin/bash

# CloudCapital Deployment Test Script
# This script tests the deployed services

set -e

echo "🧪 Testing CloudCapital Deployment"
echo "=================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    if [ $2 -eq 0 ]; then
        echo -e "${GREEN}✅ $1${NC}"
    else
        echo -e "${RED}❌ $1${NC}"
        exit 1
    fi
}

print_info() {
    echo -e "${YELLOW}ℹ️  $1${NC}"
}

# Get ALB DNS names from Terraform outputs
print_info "Getting deployment information..."

BFF_URL=""
AWS_PROVIDER_URL=""

if [ -d "infra/terraform/environments/test/bff" ]; then
    cd infra/terraform/environments/test/bff
    BFF_URL=$(terraform output -raw alb_url 2>/dev/null || echo "")
    cd ../../../../..
fi

if [ -d "infra/terraform/environments/test/aws-provider" ]; then
    cd infra/terraform/environments/test/aws-provider
    AWS_PROVIDER_URL=$(terraform output -raw alb_url 2>/dev/null || echo "")
    cd ../../../../..
fi

if [ -z "$BFF_URL" ] || [ -z "$AWS_PROVIDER_URL" ]; then
    print_info "Using localhost URLs for testing..."
    BFF_URL="http://localhost:8080"
    AWS_PROVIDER_URL="http://localhost:8081"
fi

echo "BFF URL: $BFF_URL"
echo "AWS Provider URL: $AWS_PROVIDER_URL"
echo ""

# Test 1: BFF Health Check
print_info "Testing BFF health check..."
curl -s -f "$BFF_URL/healthz" > /dev/null
print_status "BFF health check passed" $?

# Test 2: AWS Provider Health Check
print_info "Testing AWS provider health check..."
curl -s -f "$AWS_PROVIDER_URL/healthz" > /dev/null
print_status "AWS provider health check passed" $?

# Test 3: BFF Basic Overview (should work without auth in test)
print_info "Testing BFF basic overview endpoint..."
RESPONSE=$(curl -s -w "%{http_code}" "$BFF_URL/overview/basic" -o /dev/null)
if [ "$RESPONSE" = "200" ] || [ "$RESPONSE" = "401" ]; then
    print_status "BFF basic overview endpoint accessible" 0
else
    print_status "BFF basic overview endpoint failed with status $RESPONSE" 1
fi

# Test 4: AWS Provider Basic Overview
print_info "Testing AWS provider basic overview..."
RESPONSE=$(curl -s -w "%{http_code}" "$AWS_PROVIDER_URL/overview/basic" -o /dev/null)
if [ "$RESPONSE" = "200" ]; then
    print_status "AWS provider basic overview working" 0
else
    print_status "AWS provider basic overview failed with status $RESPONSE" 1
fi

# Test 5: Check DynamoDB table exists
print_info "Checking DynamoDB table..."
aws dynamodb describe-table --table-name cloudcapital-core-test --profile cloudcapital-test > /dev/null 2>&1
print_status "DynamoDB table exists" $?

# Test 6: Check ECS services
print_info "Checking ECS services..."
aws ecs describe-services --cluster default --services cloudcapital-bff-stable-test cloudcapital-aws-provider-test --profile cloudcapital-test > /dev/null 2>&1
print_status "ECS services exist" $?

# Test 7: Check ALB exists
print_info "Checking Application Load Balancers..."
aws elbv2 describe-load-balancers --names cloudcapital-bff-test cloudcapital-aws-provider-test --profile cloudcapital-test > /dev/null 2>&1
print_status "ALBs exist" $?

echo ""
echo "🎉 All tests passed! CloudCapital is deployed and running."
echo ""
echo "Next steps:"
echo "1. Set up Cognito User Pool and Client"
echo "2. Update BFF configuration with Cognito details"
echo "3. Build and test the Tauri widget"
echo "4. Configure proper authentication flow"














