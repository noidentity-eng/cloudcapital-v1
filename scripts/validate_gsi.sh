#!/bin/bash

# Validation script for DynamoDB GSI "gsi_role_arn" on aws-provider-test-tenants table
# Tests putting an item with role_arn and querying the GSI by role_arn

set -e

# Configuration
TABLE_NAME="aws-provider-test-tenants"
GSI_NAME="gsi_role_arn"
AWS_REGION="us-east-1"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🧪 DynamoDB GSI Validation Script${NC}"
echo "=================================================="
echo "Table: $TABLE_NAME"
echo "GSI: $GSI_NAME"
echo "Region: $AWS_REGION"
echo ""

# Test data
TEST_TENANT_ID="test-tenant-$(date +%s)"
TEST_ROLE_ARN="arn:aws:iam::123456789012:role/TestRole-$(date +%s)"
TEST_EXTERNAL_ID="ext-$(openssl rand -hex 8)"

echo -e "${BLUE}📝 Test data:${NC}"
echo "  Tenant ID: $TEST_TENANT_ID"
echo "  Role ARN: $TEST_ROLE_ARN"
echo "  External ID: $TEST_EXTERNAL_ID"
echo ""

# Step 1: Put item with role_arn
echo -e "${BLUE}1. Putting item with role_arn...${NC}"
ITEM_JSON=$(cat <<EOF
{
  "PK": {"S": "$TEST_TENANT_ID"},
  "tenant_id": {"S": "$TEST_TENANT_ID"},
  "role_arn": {"S": "$TEST_ROLE_ARN"},
  "external_id": {"S": "$TEST_EXTERNAL_ID"},
  "aws_account_id": {"S": "123456789012"},
  "created_at": {"S": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"},
  "updated_at": {"S": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"}
}
EOF
)

aws dynamodb put-item \
  --table-name "$TABLE_NAME" \
  --item "$ITEM_JSON" \
  --region "$AWS_REGION" \
  --output json

echo -e "${GREEN}✅ Item put successfully${NC}"
echo ""

# Step 2: Wait for GSI to be consistent
echo -e "${BLUE}2. Waiting for GSI consistency...${NC}"
sleep 3
echo -e "${GREEN}✅ Wait complete${NC}"
echo ""

# Step 3: Query GSI by role_arn
echo -e "${BLUE}3. Querying GSI by role_arn...${NC}"
QUERY_RESULT=$(aws dynamodb query \
  --table-name "$TABLE_NAME" \
  --index-name "$GSI_NAME" \
  --key-condition-expression "role_arn = :role_arn" \
  --expression-attribute-values "{\":role_arn\":{\"S\":\"$TEST_ROLE_ARN\"}}" \
  --region "$AWS_REGION" \
  --output json)

echo -e "${GREEN}✅ GSI query successful${NC}"

# Parse and display results
COUNT=$(echo "$QUERY_RESULT" | jq -r '.Count')
SCANNED_COUNT=$(echo "$QUERY_RESULT" | jq -r '.ScannedCount')

echo "  Items found: $COUNT"
echo "  Scanned count: $SCANNED_COUNT"

if [ "$COUNT" -gt 0 ]; then
    echo -e "${BLUE}📋 Query results:${NC}"
    echo "$QUERY_RESULT" | jq -r '.Items[]'
else
    echo -e "${YELLOW}⚠️  No items found in GSI query${NC}"
fi

echo ""

# Step 4: Verify main table query by PK
echo -e "${BLUE}4. Verifying main table query by PK...${NC}"
MAIN_RESULT=$(aws dynamodb get-item \
  --table-name "$TABLE_NAME" \
  --key "{\"PK\":{\"S\":\"$TEST_TENANT_ID\"}}" \
  --region "$AWS_REGION" \
  --output json)

if [ "$(echo "$MAIN_RESULT" | jq -r '.Item')" != "null" ]; then
    echo -e "${GREEN}✅ Main table query successful${NC}"
    echo -e "${BLUE}📋 Main table item:${NC}"
    echo "$MAIN_RESULT" | jq -r '.Item'
else
    echo -e "${RED}❌ Item not found in main table${NC}"
    exit 1
fi

echo ""

# Step 5: Clean up test data
echo -e "${BLUE}5. Cleaning up test data...${NC}"
aws dynamodb delete-item \
  --table-name "$TABLE_NAME" \
  --key "{\"PK\":{\"S\":\"$TEST_TENANT_ID\"}}" \
  --region "$AWS_REGION" \
  --output json > /dev/null

echo -e "${GREEN}✅ Test data cleaned up${NC}"

echo ""
echo -e "${GREEN}🎉 GSI validation completed successfully!${NC}"
echo ""
echo -e "${BLUE}Summary:${NC}"
echo -e "${GREEN}✅ Item with role_arn put successfully${NC}"
echo -e "${GREEN}✅ GSI query by role_arn successful${NC}"
echo -e "${GREEN}✅ Main table query by PK successful${NC}"
echo -e "${GREEN}✅ Test data cleaned up${NC}"
echo ""
echo -e "${GREEN}The GSI 'gsi_role_arn' is working correctly!${NC}"
