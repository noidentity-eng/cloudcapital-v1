#!/usr/bin/env bash
set -euo pipefail

# Setup Terraform S3 Backend Infrastructure
# This script creates the S3 buckets and DynamoDB tables for Terraform state storage

# ---------- CONFIG ----------
AWS_PROFILE_TEST="${AWS_PROFILE_TEST:-cloudcapital-test}"
AWS_PROFILE_PROD="${AWS_PROFILE_PROD:-cloudcapital-prod}"
AWS_REGION="${AWS_REGION:-us-east-1}"

TEST_BUCKET="tf-cloudcapital-test"
PROD_BUCKET="tf-cloudcapital-prod"
TEST_LOCK_TABLE="tf-cloudcapital-test-locks"
PROD_LOCK_TABLE="tf-cloudcapital-prod-locks"

# ---------- PRECHECKS ----------
echo "⏳ Prechecks..."
command -v aws >/dev/null || { echo "❌ aws CLI not found"; exit 1; }

echo "🔐 Using AWS profiles:"
echo "  Test: ${AWS_PROFILE_TEST}"
echo "  Prod: ${AWS_PROFILE_PROD}"
echo "  Region: ${AWS_REGION}"

# Test AWS profiles
aws sts get-caller-identity --profile "${AWS_PROFILE_TEST}" --region "${AWS_REGION}" >/dev/null
aws sts get-caller-identity --profile "${AWS_PROFILE_PROD}" --region "${AWS_REGION}" >/dev/null

# ---------- CREATE TEST BUCKET ----------
echo "🚀 Creating test S3 bucket: ${TEST_BUCKET}"
if aws s3api head-bucket --bucket "${TEST_BUCKET}" --profile "${AWS_PROFILE_TEST}" 2>/dev/null; then
    echo "✅ Test bucket already exists"
else
    aws s3api create-bucket \
        --bucket "${TEST_BUCKET}" \
        --region "${AWS_REGION}" \
        --profile "${AWS_PROFILE_TEST}"
    
    # Enable versioning
    aws s3api put-bucket-versioning \
        --bucket "${TEST_BUCKET}" \
        --versioning-configuration Status=Enabled \
        --profile "${AWS_PROFILE_TEST}"
    
    # Enable server-side encryption
    aws s3api put-bucket-encryption \
        --bucket "${TEST_BUCKET}" \
        --server-side-encryption-configuration '{
            "Rules": [
                {
                    "ApplyServerSideEncryptionByDefault": {
                        "SSEAlgorithm": "AES256"
                    }
                }
            ]
        }' \
        --profile "${AWS_PROFILE_TEST}"
    
    echo "✅ Test bucket created and configured"
fi

# ---------- CREATE PROD BUCKET ----------
echo "🚀 Creating prod S3 bucket: ${PROD_BUCKET}"
if aws s3api head-bucket --bucket "${PROD_BUCKET}" --profile "${AWS_PROFILE_PROD}" 2>/dev/null; then
    echo "✅ Prod bucket already exists"
else
    aws s3api create-bucket \
        --bucket "${PROD_BUCKET}" \
        --region "${AWS_REGION}" \
        --profile "${AWS_PROFILE_PROD}"
    
    # Enable versioning
    aws s3api put-bucket-versioning \
        --bucket "${PROD_BUCKET}" \
        --versioning-configuration Status=Enabled \
        --profile "${AWS_PROFILE_PROD}"
    
    # Enable server-side encryption
    aws s3api put-bucket-encryption \
        --bucket "${PROD_BUCKET}" \
        --server-side-encryption-configuration '{
            "Rules": [
                {
                    "ApplyServerSideEncryptionByDefault": {
                        "SSEAlgorithm": "AES256"
                    }
                }
            ]
        }' \
        --profile "${AWS_PROFILE_PROD}"
    
    echo "✅ Prod bucket created and configured"
fi

# ---------- CREATE TEST DYNAMODB TABLE ----------
echo "🚀 Creating test DynamoDB table: ${TEST_LOCK_TABLE}"
if aws dynamodb describe-table --table-name "${TEST_LOCK_TABLE}" --profile "${AWS_PROFILE_TEST}" --region "${AWS_REGION}" >/dev/null 2>&1; then
    echo "✅ Test DynamoDB table already exists"
else
    aws dynamodb create-table \
        --table-name "${TEST_LOCK_TABLE}" \
        --attribute-definitions AttributeName=LockID,AttributeType=S \
        --key-schema AttributeName=LockID,KeyType=HASH \
        --billing-mode PAY_PER_REQUEST \
        --profile "${AWS_PROFILE_TEST}" \
        --region "${AWS_REGION}"
    
    echo "⏳ Waiting for test table to be active..."
    aws dynamodb wait table-exists --table-name "${TEST_LOCK_TABLE}" --profile "${AWS_PROFILE_TEST}" --region "${AWS_REGION}"
    echo "✅ Test DynamoDB table created"
fi

# ---------- CREATE PROD DYNAMODB TABLE ----------
echo "🚀 Creating prod DynamoDB table: ${PROD_LOCK_TABLE}"
if aws dynamodb describe-table --table-name "${PROD_LOCK_TABLE}" --profile "${AWS_PROFILE_PROD}" --region "${AWS_REGION}" >/dev/null 2>&1; then
    echo "✅ Prod DynamoDB table already exists"
else
    aws dynamodb create-table \
        --table-name "${PROD_LOCK_TABLE}" \
        --attribute-definitions AttributeName=LockID,AttributeType=S \
        --key-schema AttributeName=LockID,KeyType=HASH \
        --billing-mode PAY_PER_REQUEST \
        --profile "${AWS_PROFILE_PROD}" \
        --region "${AWS_REGION}"
    
    echo "⏳ Waiting for prod table to be active..."
    aws dynamodb wait table-exists --table-name "${PROD_LOCK_TABLE}" --profile "${AWS_PROFILE_PROD}" --region "${AWS_REGION}"
    echo "✅ Prod DynamoDB table created"
fi

# ---------- SUMMARY ----------
echo
echo "🎉 Terraform backend setup complete!"
echo
echo "📋 Created resources:"
echo "  Test Environment:"
echo "    • S3 Bucket: ${TEST_BUCKET}"
echo "    • DynamoDB Table: ${TEST_LOCK_TABLE}"
echo "  Prod Environment:"
echo "    • S3 Bucket: ${PROD_BUCKET}"
echo "    • DynamoDB Table: ${PROD_LOCK_TABLE}"
echo
echo "🔧 Next steps:"
echo "  1. Run 'make migrate-test-state' to migrate existing test state"
echo "  2. Run 'make migrate-prod-state' to migrate existing prod state"
echo "  3. Use 'make deploy-test' and 'make deploy-prod' for deployments"
echo













