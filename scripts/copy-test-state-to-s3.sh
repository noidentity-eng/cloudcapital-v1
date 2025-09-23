#!/usr/bin/env bash
set -euo pipefail

# Copy existing test Terraform state to S3
# This script copies the current local state files to the S3 backend

# ---------- CONFIG ----------
AWS_PROFILE="${AWS_PROFILE:-cloudcapital-test}"
AWS_REGION="${AWS_REGION:-us-east-1}"
S3_BUCKET="tf-cloudcapital-test"

# ---------- PRECHECKS ----------
echo "⏳ Prechecks..."
command -v aws >/dev/null || { echo "❌ aws CLI not found"; exit 1; }

echo "🔐 Using AWS profile: ${AWS_PROFILE}"
echo "📦 S3 bucket: ${S3_BUCKET}"

# Test AWS profile
aws sts get-caller-identity --profile "${AWS_PROFILE}" --region "${AWS_REGION}" >/dev/null

# ---------- COPY STATE FILES ----------
SERVICES=("cognito" "ddb" "aws-provider" "bff")

for service in "${SERVICES[@]}"; do
    SERVICE_DIR="infra/terraform/environments/test/${service}"
    STATE_FILE="${SERVICE_DIR}/terraform.tfstate"
    S3_KEY="test/${service}/terraform.tfstate"
    
    if [ -f "$STATE_FILE" ] && [ -s "$STATE_FILE" ]; then
        echo "📦 Copying ${service} state to S3..."
        aws s3 cp "$STATE_FILE" "s3://${S3_BUCKET}/${S3_KEY}" \
            --profile "${AWS_PROFILE}" \
            --region "${AWS_REGION}" \
            --sse AES256
        
        echo "✅ ${service} state copied to s3://${S3_BUCKET}/${S3_KEY}"
    else
        echo "⚠️  No state file found for ${service}: ${STATE_FILE}"
    fi
done

# ---------- SUMMARY ----------
echo
echo "🎉 State copy complete!"
echo
echo "📋 Copied state files:"
for service in "${SERVICES[@]}"; do
    SERVICE_DIR="infra/terraform/environments/test/${service}"
    STATE_FILE="${SERVICE_DIR}/terraform.tfstate"
    S3_KEY="test/${service}/terraform.tfstate"
    
    if [ -f "$STATE_FILE" ] && [ -s "$STATE_FILE" ]; then
        echo "  ✅ ${service} → s3://${S3_BUCKET}/${S3_KEY}"
    else
        echo "  ⚠️  ${service} (no state file)"
    fi
done
echo
echo "🔧 Next steps:"
echo "  1. Run 'make migrate-test-state' to initialize Terraform with S3 backend"
echo "  2. Verify state with: terraform -chdir=infra/terraform/environments/test/<service> state list"
echo













