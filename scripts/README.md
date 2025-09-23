# CloudCapital Scripts

This directory contains utility scripts for CloudCapital deployment and testing.

## Scripts

### `bootstrap-test-env.sh`

Bootstrap script that creates the foundational infrastructure for the test environment:

- Creates Cognito User Pool with public app client
- Creates DynamoDB table
- Updates `.env.test` files with real configuration values
- Displays Hosted UI authorize URL for testing

**Usage:**

```bash
./scripts/bootstrap-test-env.sh
```

**Prerequisites:**

- AWS CLI configured with `cloudcapital-test` profile
- Terraform installed
- `jq` installed for JSON parsing

### `test-cognito.sh`

Test script that verifies the Cognito setup:

- Checks User Pool existence and accessibility
- Verifies app client is public (no secret)
- Validates OAuth flows and scopes
- Confirms callback and logout URLs
- Tests Hosted UI domain accessibility

**Usage:**

```bash
./scripts/test-cognito.sh
```

**Prerequisites:**

- Cognito infrastructure deployed via bootstrap script
- AWS CLI configured with `cloudcapital-test` profile

### `test-deployment.sh`

Comprehensive test script for the entire deployment:

- Tests all service health checks
- Verifies infrastructure components
- Checks DynamoDB table existence
- Validates ECS services and ALBs

**Usage:**

```bash
./scripts/test-deployment.sh
```

## Environment Variables

The scripts use the following environment variables:

- `AWS_PROFILE`: AWS profile to use (default: `cloudcapital-test`)
- `AWS_REGION`: AWS region (default: `us-east-1`)

## Output

All scripts provide colored output:

- ✅ Green: Success
- ❌ Red: Error
- ℹ️ Yellow: Information
- 🔧 Blue: Step in progress

## Error Handling

Scripts will exit with non-zero status codes on failure, making them suitable for CI/CD pipelines.














