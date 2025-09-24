#!/bin/bash
set -e

echo "🧪 AWS Provider Debug Deployment Test"
echo "====================================="

# Configuration
ALB_URL="http://bff-test-alb-550886224.us-east-1.elb.amazonaws.com"
TENANT_ID="t_74f844b8-9001-706d-2266-52d5b8883256"
AWS_PROFILE="cloudcapital-test"

echo "📋 Test Configuration:"
echo "  ALB URL: ${ALB_URL}"
echo "  Tenant ID: ${TENANT_ID}"
echo "  AWS Profile: ${AWS_PROFILE}"
echo ""

# Test 1: Health Check
echo "🏥 Test 1: Health Check"
echo "GET ${ALB_URL}/provider/healthz"
if curl -f -s "${ALB_URL}/provider/healthz" | jq .; then
    echo "✅ Health check passed"
else
    echo "❌ Health check failed"
    exit 1
fi
echo ""

# Test 2: Debug Endpoint
echo "🐛 Test 2: Debug Endpoint"
echo "GET ${ALB_URL}/provider/_debug/tenant/${TENANT_ID}"
if curl -f -s "${ALB_URL}/provider/_debug/tenant/${TENANT_ID}" | jq .; then
    echo "✅ Debug endpoint accessible"
else
    echo "❌ Debug endpoint failed"
fi
echo ""

# Test 3: Failing Endpoint (This should generate debug logs)
echo "💥 Test 3: Failing Endpoint (This will generate debug logs)"
echo "GET ${ALB_URL}/provider/overview/basic?tenant_id=${TENANT_ID}"
echo "This request should fail and generate detailed debug logs..."
if curl -f -s "${ALB_URL}/provider/overview/basic?tenant_id=${TENANT_ID}" | jq .; then
    echo "✅ Endpoint succeeded (unexpected)"
else
    echo "❌ Endpoint failed as expected (this generates debug logs)"
fi
echo ""

# Test 4: Check CloudWatch Logs
echo "📊 Test 4: Checking CloudWatch Logs"
echo "Getting recent logs for tenant: ${TENANT_ID}"
aws logs filter-log-events \
    --log-group-name "/aws/ecs/aws-provider-test" \
    --start-time $(date -d '5 minutes ago' +%s)000 \
    --filter-pattern "{ $.tenant_id = \"${TENANT_ID}\" }" \
    --profile "${AWS_PROFILE}" \
    --region "us-east-1" \
    --query 'events[*].message' \
    --output text | head -10

echo ""
echo "✅ Test completed!"
echo ""
echo "📝 Next Steps:"
echo "1. Run the log analysis script: ./analyze-debug-logs.sh"
echo "2. Check CloudWatch console for detailed logs"
echo "3. Look for AssumeRole error details in the logs"
echo ""
echo "🔍 The debug logs should now show:"
echo "- Tenant configuration retrieval from DynamoDB"
echo "- AssumeRole parameters being passed to AWS STS"
echo "- Full error response from AWS"
echo "- All AWS service calls with parameters"
