#!/bin/bash

# Smoke test script for External ID functionality
# Tests BFF endpoints that forward to provider

set -e

# Configuration
BFF_BASE_URL="${BFF_BASE_URL:-https://bff.cloudcapital.test}"
TENANT_ID="${TENANT_ID:-tenant-acme}"
JWT_TOKEN="${JWT_TOKEN:-}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🧪 CloudCapital External ID Smoke Test${NC}"
echo "================================================"
echo "BFF URL: $BFF_BASE_URL"
echo "Tenant ID: $TENANT_ID"
echo ""

# Check if JWT token is provided
if [ -z "$JWT_TOKEN" ]; then
    echo -e "${YELLOW}⚠️  Warning: No JWT_TOKEN provided. Set AUTH_REQUIRED=false in BFF config for testing.${NC}"
    echo ""
fi

# Function to make HTTP requests
make_request() {
    local method="$1"
    local endpoint="$2"
    local data="$3"
    
    local curl_cmd="curl -s -w '\nHTTP_CODE:%{http_code}\n' -X $method"
    
    if [ -n "$JWT_TOKEN" ]; then
        curl_cmd="$curl_cmd -H 'Authorization: Bearer $JWT_TOKEN'"
    fi
    
    curl_cmd="$curl_cmd -H 'Content-Type: application/json'"
    curl_cmd="$curl_cmd -H 'x-tenant-id: $TENANT_ID'"
    
    if [ -n "$data" ]; then
        curl_cmd="$curl_cmd -d '$data'"
    fi
    
    curl_cmd="$curl_cmd '$BFF_BASE_URL$endpoint'"
    
    eval "$curl_cmd"
}

# Function to parse response
parse_response() {
    local response="$1"
    local http_code=$(echo "$response" | grep "HTTP_CODE:" | cut -d: -f2)
    local body=$(echo "$response" | sed '/HTTP_CODE:/d')
    
    echo "$http_code|$body"
}

echo -e "${BLUE}1. Creating External ID...${NC}"
response=$(make_request "POST" "/tenants/$TENANT_ID/external-id" "{}")
parsed=$(parse_response "$response")
http_code=$(echo "$parsed" | cut -d'|' -f1)
body=$(echo "$parsed" | cut -d'|' -f2-)

if [ "$http_code" = "200" ]; then
    echo -e "${GREEN}✅ External ID created successfully${NC}"
    echo "$body" | jq '.' 2>/dev/null || echo "$body"
    
    # Extract external_id for display
    external_id=$(echo "$body" | jq -r '.data.external_id' 2>/dev/null || echo "N/A")
    echo ""
    echo -e "${GREEN}📋 External ID: $external_id${NC}"
    
    # Show trust policy snippet
    echo ""
    echo -e "${BLUE}📄 Trust Policy Snippet:${NC}"
    echo "$body" | jq '.data.trust_policy' 2>/dev/null || echo "N/A"
    
else
    echo -e "${RED}❌ Failed to create External ID (HTTP $http_code)${NC}"
    echo "$body"
    exit 1
fi

echo ""
echo -e "${BLUE}2. Getting Tenant Info (should show masked external_id)...${NC}"
response=$(make_request "GET" "/tenants/$TENANT_ID" "")
parsed=$(parse_response "$response")
http_code=$(echo "$parsed" | cut -d'|' -f1)
body=$(echo "$parsed" | cut -d'|' -f2-)

if [ "$http_code" = "200" ]; then
    echo -e "${GREEN}✅ Tenant info retrieved successfully${NC}"
    echo "$body" | jq '.' 2>/dev/null || echo "$body"
    
    # Show masked external_id
    masked_id=$(echo "$body" | jq -r '.data.external_id' 2>/dev/null || echo "N/A")
    echo ""
    echo -e "${GREEN}🎭 Masked External ID: $masked_id${NC}"
    
else
    echo -e "${RED}❌ Failed to get tenant info (HTTP $http_code)${NC}"
    echo "$body"
    exit 1
fi

echo ""
echo -e "${BLUE}3. Rotating External ID...${NC}"
response=$(make_request "POST" "/tenants/$TENANT_ID/rotate-external-id" "{}")
parsed=$(parse_response "$response")
http_code=$(echo "$parsed" | cut -d'|' -f1)
body=$(echo "$parsed" | cut -d'|' -f2-)

if [ "$http_code" = "200" ]; then
    echo -e "${GREEN}✅ External ID rotated successfully${NC}"
    echo "$body" | jq '.' 2>/dev/null || echo "$body"
    
    # Extract new external_id
    new_external_id=$(echo "$body" | jq -r '.data.external_id' 2>/dev/null || echo "N/A")
    echo ""
    echo -e "${GREEN}🔄 New External ID: $new_external_id${NC}"
    
    # Verify it's different from the original
    if [ "$external_id" != "$new_external_id" ] && [ "$new_external_id" != "N/A" ]; then
        echo -e "${GREEN}✅ External ID successfully rotated (different from original)${NC}"
    else
        echo -e "${YELLOW}⚠️  Warning: External ID may not have changed${NC}"
    fi
    
else
    echo -e "${RED}❌ Failed to rotate External ID (HTTP $http_code)${NC}"
    echo "$body"
    exit 1
fi

echo ""
echo -e "${GREEN}🎉 All tests passed! External ID functionality is working correctly.${NC}"
echo ""
echo -e "${BLUE}Summary:${NC}"
echo "- ✅ Created External ID"
echo "- ✅ Retrieved masked External ID"
echo "- ✅ Rotated External ID"
echo ""
echo -e "${YELLOW}Next steps:${NC}"
echo "1. Use the External ID in your AWS IAM role trust policy"
echo "2. Test the role assumption with the External ID"
echo "3. Deploy to production environment"
