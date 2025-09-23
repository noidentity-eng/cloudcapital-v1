#!/usr/bin/env bash
set -euo pipefail

# Migrate Terraform State to S3 Backend
# This script migrates existing local state files to S3

# ---------- CONFIG ----------
AWS_PROFILE_TEST="${AWS_PROFILE_TEST:-cloudcapital-test}"
AWS_PROFILE_PROD="${AWS_PROFILE_PROD:-cloudcapital-prod}"
AWS_REGION="${AWS_REGION:-us-east-1}"

ENVIRONMENT="${1:-test}"

if [ "$ENVIRONMENT" = "test" ]; then
    AWS_PROFILE="${AWS_PROFILE_TEST}"
    BACKEND_CONFIG="backend=test"
elif [ "$ENVIRONMENT" = "prod" ]; then
    AWS_PROFILE="${AWS_PROFILE_PROD}"
    BACKEND_CONFIG="backend=prod"
else
    echo "❌ Invalid environment. Use 'test' or 'prod'"
    exit 1
fi

# ---------- PRECHECKS ----------
echo "⏳ Prechecks..."
command -v terraform >/dev/null || { echo "❌ terraform not found"; exit 1; }
command -v aws >/dev/null || { echo "❌ aws CLI not found"; exit 1; }

echo "🔐 Migrating ${ENVIRONMENT} environment state to S3"
echo "  Using AWS profile: ${AWS_PROFILE}"
echo "  Region: ${AWS_REGION}"

# Test AWS profile
aws sts get-caller-identity --profile "${AWS_PROFILE}" --region "${AWS_REGION}" >/dev/null

# ---------- MIGRATE STATE FOR EACH SERVICE ----------
SERVICES=("cognito" "ddb" "aws-provider" "bff")

for service in "${SERVICES[@]}"; do
    SERVICE_DIR="infra/terraform/environments/${ENVIRONMENT}/${service}"
    
    if [ -d "$SERVICE_DIR" ]; then
        echo "🚀 Migrating state for ${service}..."
        
        cd "$SERVICE_DIR"
        
        # Initialize with backend
        terraform init -backend-config="${BACKEND_CONFIG}"
        
        # Migrate state if local state exists
        if [ -f "terraform.tfstate" ] && [ -s "terraform.tfstate" ]; then
            echo "  📦 Migrating local state to S3..."
            terraform init -migrate-state -backend-config="${BACKEND_CONFIG}"
            echo "  ✅ ${service} state migrated"
        else
            echo "  ℹ️  No local state found for ${service}, using S3 backend"
        fi
        
        cd - > /dev/null
    else
        echo "  ⚠️  Service directory not found: ${SERVICE_DIR}"
    fi
done

# ---------- SUMMARY ----------
echo
echo "🎉 State migration complete for ${ENVIRONMENT} environment!"
echo
echo "📋 Migrated services:"
for service in "${SERVICES[@]}"; do
    SERVICE_DIR="infra/terraform/environments/${ENVIRONMENT}/${service}"
    if [ -d "$SERVICE_DIR" ]; then
        echo "  ✅ ${service}"
    else
        echo "  ⚠️  ${service} (directory not found)"
    fi
done
echo
echo "🔧 Next steps:"
echo "  1. Verify state with: terraform -chdir=infra/terraform/environments/${ENVIRONMENT}/<service> state list"
echo "  2. Run deployments with: make deploy-${ENVIRONMENT}"
echo













