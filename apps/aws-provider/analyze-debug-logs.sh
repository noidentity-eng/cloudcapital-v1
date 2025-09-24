#!/bin/bash
set -e

echo "🔍 AWS Provider Debug Log Analysis"
echo "================================="

# Configuration
AWS_PROFILE="cloudcapital-test"
AWS_REGION="us-east-1"
LOG_GROUP="/aws/ecs/aws-provider-test"
TENANT_ID="t_74f844b8-9001-706d-2266-52d5b8883256"

echo "📋 Analysis Configuration:"
echo "  AWS Profile: ${AWS_PROFILE}"
echo "  AWS Region: ${AWS_REGION}"
echo "  Log Group: ${LOG_GROUP}"
echo "  Tenant ID: ${TENANT_ID}"
echo ""

# Function to get recent logs
get_recent_logs() {
    echo "📊 Getting recent logs (last 10 minutes)..."
    aws logs filter-log-events \
        --log-group-name "${LOG_GROUP}" \
        --start-time $(date -d '10 minutes ago' +%s)000 \
        --profile "${AWS_PROFILE}" \
        --region "${AWS_REGION}" \
        --query 'events[*].[timestamp,message]' \
        --output table
}

# Function to get logs for specific tenant
get_tenant_logs() {
    echo "🎯 Getting logs for tenant: ${TENANT_ID}"
    aws logs filter-log-events \
        --log-group-name "${LOG_GROUP}" \
        --start-time $(date -d '1 hour ago' +%s)000 \
        --filter-pattern "{ $.tenant_id = \"${TENANT_ID}\" }" \
        --profile "${AWS_PROFILE}" \
        --region "${AWS_REGION}" \
        --query 'events[*].[timestamp,message]' \
        --output table
}

# Function to get AssumeRole errors
get_assume_role_errors() {
    echo "❌ Getting AssumeRole errors..."
    aws logs filter-log-events \
        --log-group-name "${LOG_GROUP}" \
        --start-time $(date -d '1 hour ago' +%s)000 \
        --filter-pattern "{ $.event = \"AssumeRole failed\" }" \
        --profile "${AWS_PROFILE}" \
        --region "${AWS_REGION}" \
        --query 'events[*].[timestamp,message]' \
        --output table
}

# Function to get debug logs
get_debug_logs() {
    echo "🐛 Getting debug logs..."
    aws logs filter-log-events \
        --log-group-name "${LOG_GROUP}" \
        --start-time $(date -d '1 hour ago' +%s)000 \
        --filter-pattern "{ $.level = \"debug\" }" \
        --profile "${AWS_PROFILE}" \
        --region "${AWS_REGION}" \
        --query 'events[*].[timestamp,message]' \
        --output table
}

# Function to get structured JSON logs
get_json_logs() {
    echo "📋 Getting structured JSON logs..."
    aws logs filter-log-events \
        --log-group-name "${LOG_GROUP}" \
        --start-time $(date -d '1 hour ago' +%s)000 \
        --profile "${AWS_PROFILE}" \
        --region "${AWS_REGION}" \
        --query 'events[*].message' \
        --output text | jq -r '.'
}

# Main menu
echo "Choose analysis option:"
echo "1. Recent logs (last 10 minutes)"
echo "2. Tenant-specific logs"
echo "3. AssumeRole errors"
echo "4. Debug logs"
echo "5. All structured logs"
echo "6. Follow logs in real-time"
echo ""

read -p "Enter your choice (1-6): " choice

case $choice in
    1)
        get_recent_logs
        ;;
    2)
        get_tenant_logs
        ;;
    3)
        get_assume_role_errors
        ;;
    4)
        get_debug_logs
        ;;
    5)
        get_json_logs
        ;;
    6)
        echo "📡 Following logs in real-time (Ctrl+C to stop)..."
        aws logs tail "${LOG_GROUP}" --follow --profile "${AWS_PROFILE}" --region "${AWS_REGION}"
        ;;
    *)
        echo "Invalid choice. Exiting."
        exit 1
        ;;
esac

echo ""
echo "✅ Log analysis completed!"
echo ""
echo "💡 Tips:"
echo "- Use option 6 to follow logs in real-time"
echo "- Use option 3 to see AssumeRole errors specifically"
echo "- Use option 2 to see all logs for your tenant"
echo "- Use option 4 to see debug-level logs"
