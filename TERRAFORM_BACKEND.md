# Terraform Backend Configuration

This document describes the Terraform S3 backend setup for CloudCapital infrastructure.

## Overview

Terraform state is stored in S3 buckets with DynamoDB locking to ensure safe concurrent operations:

- **Test Environment**: `tf-cloudcapital-test` bucket
- **Prod Environment**: `tf-cloudcapital-prod` bucket

## S3 Backend Structure

### Test Environment

```
s3://tf-cloudcapital-test/
├── test/cognito/terraform.tfstate
├── test/ddb/terraform.tfstate
├── test/aws-provider/terraform.tfstate
└── test/bff/terraform.tfstate
```

### Prod Environment

```
s3://tf-cloudcapital-prod/
├── prod/cognito/terraform.tfstate
├── prod/ddb/terraform.tfstate
├── prod/aws-provider/terraform.tfstate
└── prod/bff/terraform.tfstate
```

## DynamoDB Locking

State locking is handled by DynamoDB tables:

- **Test**: `tf-cloudcapital-test-locks`
- **Prod**: `tf-cloudcapital-prod-locks`

## Setup Instructions

### 1. Create S3 Backend Infrastructure

```bash
make setup-backend
```

This creates:

- S3 buckets with versioning and encryption
- DynamoDB tables for state locking
- Proper IAM permissions

### 2. Copy Existing State (if migrating)

```bash
make copy-test-state
```

This copies existing local state files to S3.

### 3. Migrate to S3 Backend

```bash
# For test environment
make migrate-test-state

# For prod environment
make migrate-prod-state
```

This initializes Terraform with the S3 backend and migrates local state.

## Backend Configuration

Each service has its own `backend.tf` file:

```hcl
terraform {
  backend "s3" {
    bucket         = "tf-cloudcapital-test"  # or tf-cloudcapital-prod
    key            = "test/cognito/terraform.tfstate"  # or prod/cognito/terraform.tfstate
    region         = "us-east-1"
    profile        = "cloudcapital-test"  # or cloudcapital-prod
    encrypt        = true
    dynamodb_table = "tf-cloudcapital-test-locks"  # or tf-cloudcapital-prod-locks
  }
}
```

## Usage

### Deploying Infrastructure

```bash
# Test environment
make deploy-ddb
make deploy-aws-provider
make deploy-bff

# Prod environment (when ready)
make deploy-prod-ddb
make deploy-prod-aws-provider
make deploy-prod-bff
```

### Working with State

```bash
# List resources
terraform -chdir=infra/terraform/environments/test/cognito state list

# Import resources
terraform -chdir=infra/terraform/environments/test/cognito import aws_cognito_user_pool.this us-east-1_XXXXXXXXX

# Remove resources
terraform -chdir=infra/terraform/environments/test/cognito state rm aws_cognito_user_pool.this
```

## Security Features

- **Encryption**: All state files encrypted with AES256
- **Versioning**: S3 bucket versioning enabled
- **Locking**: DynamoDB prevents concurrent modifications
- **Access Control**: Uses AWS profiles for authentication

## Troubleshooting

### State Lock Issues

If you encounter state lock issues:

```bash
# Force unlock (use with caution)
terraform -chdir=infra/terraform/environments/test/cognito force-unlock <lock-id>
```

### Backend Migration Issues

If migration fails:

1. Check AWS credentials and permissions
2. Verify S3 bucket and DynamoDB table exist
3. Ensure no other Terraform processes are running
4. Check for conflicting state files

### Access Denied Errors

Ensure your AWS profile has the following permissions:

- `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject` on the state bucket
- `dynamodb:GetItem`, `dynamodb:PutItem`, `dynamodb:DeleteItem` on the lock table

## Best Practices

1. **Never edit state files manually**
2. **Always use `terraform plan` before `apply`**
3. **Use workspaces for multiple environments**
4. **Regularly backup state files**
5. **Monitor DynamoDB table for lock issues**

## Commands Reference

```bash
# Setup
make setup-backend                    # Create S3 buckets and DynamoDB tables
make copy-test-state                  # Copy existing state to S3
make migrate-test-state               # Migrate test state to S3 backend
make migrate-prod-state               # Migrate prod state to S3 backend

# Deployment
make deploy-ddb                       # Deploy test DynamoDB
make deploy-aws-provider              # Deploy test AWS provider
make deploy-bff                       # Deploy test BFF

# Cleanup
make clean-ddb                        # Destroy test DynamoDB
make clean-aws-provider               # Destroy test AWS provider
make clean-bff                        # Destroy test BFF
```













