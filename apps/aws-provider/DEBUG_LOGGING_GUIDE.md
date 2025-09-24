# AWS Provider Debug Logging Guide

## Overview

This guide explains the comprehensive debug logging that has been added to the AWS provider service to help debug the AssumeRole error you're encountering:

```
"An error occurred (AccessDenied) when calling the AssumeRole operation: User: arn:aws:sts::874962954977:assumed-role/aws-provider-test-task-role/8535b7a3b886491d9d6a8ecd7dfbad6d is not authorized to perform: sts:AssumeRole on resource: arn:aws:iam::941377115419:role/CloudCapitalMonitoredRole"
```

## Debug Logging Added

### 1. AssumeRole Operations (`app/aws/assume.py`)

**What's logged:**

- Tenant data and cache status
- AssumeRole parameters (RoleArn, RoleSessionName, ExternalId, DurationSeconds)
- STS client region and configuration
- Full error responses from AWS STS
- Credential caching details

**Key debug messages:**

```json
{
  "event": "Starting AssumeRole process",
  "tenant_id": "t_74f844b8-9001-706d-2266-52d5b8883256",
  "tenant_data": {...},
  "cache_size": 0
}

{
  "event": "Calling STS AssumeRole",
  "tenant_id": "t_74f844b8-9001-706d-2266-52d5b8883256",
  "sts_parameters": {
    "RoleArn": "arn:aws:iam::941377115419:role/CloudCapitalMonitoredRole",
    "RoleSessionName": "cloudcapital-provider",
    "ExternalId": "external-id-value",
    "DurationSeconds": 3600
  },
  "sts_region": "us-east-1"
}

{
  "event": "AssumeRole failed",
  "tenant_id": "t_74f844b8-9001-706d-2266-52d5b8883256",
  "role_arn": "arn:aws:iam::941377115419:role/CloudCapitalMonitoredRole",
  "error_code": "AccessDenied",
  "error_message": "User: arn:aws:sts::874962954977:assumed-role/aws-provider-test-task-role/8535b7a3b886491d9d6a8ecd7dfbad6d is not authorized to perform: sts:AssumeRole on resource: arn:aws:iam::941377115419:role/CloudCapitalMonitoredRole",
  "full_error_response": {...},
  "assume_role_params": {...}
}
```

### 2. Tenant Configuration Retrieval (`app/tenants.py`)

**What's logged:**

- DynamoDB table name and cache status
- DynamoDB get_item parameters
- DynamoDB response details
- Tenant configuration parsing
- Cache hit/miss information

**Key debug messages:**

```json
{
  "event": "Getting tenant config",
  "tenant_id": "t_74f844b8-9001-706d-2266-52d5b8883256",
  "table_name": "cloudcapital-core-test",
  "cache_size": 0
}

{
  "event": "DynamoDB get_item parameters",
  "tenant_id": "t_74f844b8-9001-706d-2266-52d5b8883256",
  "table_name": "cloudcapital-core-test",
  "key": {
    "PK": {"S": "t_74f844b8-9001-706d-2266-52d5b8883256"},
    "SK": {"S": "TENANT"}
  },
  "consistent_read": true
}

{
  "event": "Tenant config loaded successfully",
  "tenant_id": "t_74f844b8-9001-706d-2266-52d5b8883256",
  "tenant_name": "Test Tenant",
  "aws_account_id": "941377115419",
  "role_arn": "arn:aws:iam::941377115419:role/CloudCapitalMonitoredRole",
  "status": "ACTIVE"
}
```

### 3. AWS Service Client Calls

**Cost Explorer (`app/aws/ce_client.py`):**

- API parameters and region
- Response structure and result counts
- Error details with full context

**Organizations (`app/aws/orgs.py`):**

- API call parameters
- Response structure
- Account mapping details

**Client Creation (`app/aws/clients.py`):**

- Credential details (masked for security)
- Client configuration
- Region information

### 4. API Endpoint Logging (`app/routers/basic.py`)

**What's logged:**

- Request parameters (tenant_id, headers)
- Tenant resolution process
- Configuration details
- Response data

## How to Use the Debug Logging

### 1. Enable Debug Mode

Set the log level to DEBUG in your environment:

```bash
export LOG_LEVEL=DEBUG
```

### 2. Run the Test Script

```bash
cd apps/aws-provider
python test_debug_logging.py
```

### 3. Check Application Logs

When you make the failing request:

```bash
curl "http://bff-test-alb-550886224.us-east-1.elb.amazonaws.com/provider/overview/basic?tenant_id=t_74f844b8-9001-706d-2266-52d5b8883256"
```

Look for these log entries in your application logs:

1. **Tenant Resolution:**

   ```json
   {"event": "Basic overview request received", "tenant_id": "t_74f844b8-9001-706d-2266-52d5b8883256", ...}
   ```

2. **DynamoDB Lookup:**

   ```json
   {"event": "Getting tenant config", "tenant_id": "t_74f844b8-9001-706d-2266-52d5b8883256", ...}
   ```

3. **AssumeRole Attempt:**

   ```json
   {"event": "Calling STS AssumeRole", "tenant_id": "t_74f844b8-9001-706d-2266-52d5b8883256", ...}
   ```

4. **Error Details:**
   ```json
   {"event": "AssumeRole failed", "error_code": "AccessDenied", "error_message": "...", ...}
   ```

## Debugging Your Specific Error

Based on your error message, the issue is:

**Problem:** The ECS task role `aws-provider-test-task-role` in account `874962954977` cannot assume the role `CloudCapitalMonitoredRole` in account `941377115419`.

**Root Cause Analysis:**

1. **Trust Policy Issue:** The `CloudCapitalMonitoredRole` in account `941377115419` doesn't trust the ECS task role in account `874962954977`.

2. **External ID Mismatch:** The External ID in the trust policy doesn't match what's being passed.

3. **Role ARN Issue:** The role ARN being used might be incorrect.

**What to Check:**

1. **Trust Policy on `CloudCapitalMonitoredRole`:**

   ```json
   {
     "Version": "2012-10-17",
     "Statement": [
       {
         "Effect": "Allow",
         "Principal": {
           "AWS": "arn:aws:iam::874962954977:role/aws-provider-test-task-role"
         },
         "Action": "sts:AssumeRole",
         "Condition": {
           "StringEquals": {
             "sts:ExternalId": "your-external-id-here"
           }
         }
       }
     ]
   }
   ```

2. **External ID in DynamoDB:** Check that the `external_id` in your tenant record matches what's in the trust policy.

3. **Role ARN Format:** Ensure the role ARN is correctly formatted as `arn:aws:iam::941377115419:role/CloudCapitalMonitoredRole`.

## Next Steps

1. **Run the test script** to see the detailed debug logs
2. **Check the trust policy** on the `CloudCapitalMonitoredRole` in account `941377115419`
3. **Verify the External ID** matches between DynamoDB and the trust policy
4. **Confirm the role ARN** is correct in your tenant configuration

The debug logging will show you exactly what parameters are being passed to the AssumeRole call, making it easy to identify the mismatch.
