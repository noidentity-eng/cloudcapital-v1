# Multi-Tenant AWS Provider

## Overview

The AWS provider service has been refactored to support multi-tenant operations. Each request now:

1. Looks up tenant metadata in DynamoDB table `cloudcapital-core-test`
2. Derives the Role ARN and ExternalId from the tenant record
3. Calls STS:AssumeRole to obtain short-lived credentials
4. Uses those credentials to query AWS (Cost Explorer, CUR, etc.) for that tenant

## Data Flow

```
Request → Extract tenant_id → DDB Lookup → STS AssumeRole → AWS API Call → Response
```

### 1. Tenant ID Extraction

- From path parameter: `/costs/top-services/{tenant_id}`
- From header: `X-Tenant-Id`

### 2. DynamoDB Lookup

- Table: `cloudcapital-core-test`
- Key: `PK: TENANT#{tenant_id}`, `SK: META`
- Returns: `aws_account_id`, `external_id`, `role_name`, `role_arn`, `status`

### 3. STS AssumeRole

- Role ARN: `arn:aws:iam::{aws_account_id}:role/{role_name}`
- External ID: From tenant record
- Session Name: `cloudcapital-provider`
- Duration: 3600 seconds (1 hour)
- Cached for 3300 seconds (55 minutes) to reduce STS calls

### 4. AWS API Calls

- Uses assumed credentials to call Cost Explorer, S3, Organizations, etc.
- Each tenant gets isolated access to their own AWS account

## Environment Variables

```bash
DDB_TABLE_NAME=cloudcapital-core-test
ASSUME_ROLE_SESSION_NAME=cloudcapital-provider
ASSUME_ROLE_DURATION_SECONDS=3600
DEFAULT_TENANT_ROLE_NAME=CloudCapitalMonitoredRole
AWS_REGION=us-east-1
CRED_CACHE_TTL_SECONDS=3300
```

## DynamoDB Schema

### Tenant Record

```json
{
  "PK": { "S": "TENANT#tenant-123" },
  "SK": { "S": "META" },
  "tenant_id": { "S": "tenant-123" },
  "aws_account_id": { "S": "123456789012" },
  "external_id": { "S": "unique-external-id" },
  "role_name": { "S": "CloudCapitalMonitoredRole" },
  "role_arn": {
    "S": "arn:aws:iam::123456789012:role/CloudCapitalMonitoredRole"
  },
  "status": { "S": "ACTIVE" }
}
```

## IAM Requirements

### Provider ECS Task Role Policy

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DDBReadTenant",
      "Effect": "Allow",
      "Action": ["dynamodb:GetItem"],
      "Resource": "arn:aws:dynamodb:REGION:ACCOUNT_ID:table/cloudcapital-core-test"
    },
    {
      "Sid": "AssumeAnyMonitoredRole",
      "Effect": "Allow",
      "Action": ["sts:AssumeRole"],
      "Resource": "arn:aws:iam::*:role/CloudCapitalMonitoredRole"
    }
  ]
}
```

### Tenant Role Trust Policy (in each tenant account)

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "TrustProviderWithExternalId",
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::PROVIDER_ACCOUNT_ID:role/aws-provider-test-task-role"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "sts:ExternalId": "EXTERNAL_ID_FROM_DDB"
        }
      }
    }
  ]
}
```

## API Endpoints

### New Tenant-Specific Endpoints

- `GET /provider/costs/top-services/{tenant_id}` - Top services by cost
- `GET /provider/costs/anomalies/{tenant_id}` - Cost anomalies
- `GET /provider/costs/account-summary/{tenant_id}` - Account cost summary

### Error Handling

- **404**: Tenant not found in DynamoDB
- **403**: STS AssumeRole failed (invalid external ID, role not found, etc.)
- **500**: Infrastructure errors (DDB unavailable, etc.)

## Caching

- **In-memory cache**: Assumed credentials cached per tenant
- **TTL**: 3300 seconds (55 minutes) with 30-second safety buffer
- **Cache key**: `tenant_id`
- **Cache invalidation**: Automatic expiry, no manual invalidation needed

## Security

- **External ID**: Required for all AssumeRole calls, prevents confused deputy attacks
- **Least privilege**: Each tenant role has minimal required permissions
- **Credential isolation**: No cross-tenant credential leakage
- **Audit trail**: All STS calls logged with tenant context

## Testing

Run the test suite:

```bash
cd apps/aws-provider
python -m pytest tests/ -v
```

### Test Coverage

- **DDB operations**: Tenant record retrieval, error handling
- **STS AssumeRole**: Success, failure, caching, expiry
- **Endpoints**: Different tenants yield different credentials
- **Error scenarios**: Missing tenant, invalid external ID, etc.

## Migration Notes

- Existing single-tenant endpoints remain unchanged
- New tenant-specific endpoints use the new flow
- Gradual migration path: both patterns can coexist
- No breaking changes to existing API contracts
