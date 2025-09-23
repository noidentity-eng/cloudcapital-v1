# CloudCapital Tenant Handoff Files

This directory contains the files needed to set up CloudCapital monitoring in your AWS account.

## Files Overview

### 1. `TRUST_POLICY_TEMPLATE.json`

Trust policy template for your IAM role that CloudCapital will assume.

**Usage:**

1. Replace `<PROVIDER_ACCOUNT_ID>` with CloudCapital's AWS account ID
2. Replace `<PROVIDER_ROLE_NAME>` with CloudCapital's provider role name
3. Replace `<EXTERNAL_ID>` with your unique external ID (provided by CloudCapital)
4. Attach this policy to your monitoring role

### 2. `eventbridge_rule.tf`

Terraform configuration to forward STS AssumeRole events to CloudCapital's EventBridge bus.

**Usage:**

1. Set the `provider_bus_arn` variable to CloudCapital's EventBridge bus ARN
2. Set the `tenant_monitored_role_arn` variable to your role that CloudCapital will assume
3. Apply with `terraform apply`

## Setup Instructions

### Step 1: Get Your External ID

Call the CloudCapital API to create or retrieve your external ID:

```bash
# Create external ID
curl -X POST "https://api.cloudcapital.com/tenants/your-tenant-id/external-id" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "x-tenant-id: your-tenant-id"

# Response includes:
# - external_id: Your unique external ID
# - trust_policy: Ready-to-use trust policy
# - tenant_handoff_files: Paths to these files
```

### Step 2: Create Your Monitoring Role

1. Create an IAM role in your AWS account
2. Use the trust policy from the API response (or use the template with your external ID)
3. Attach the necessary permissions for CloudCapital to monitor your costs

### Step 3: Set Up Event Monitoring

1. Ensure CloudTrail is enabled in your account
2. Use the provided Terraform configuration to set up EventBridge rules
3. This will forward STS AssumeRole events to CloudCapital for monitoring

## Example Trust Policy

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowCloudCapitalAssumeWithExternalId",
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::874962954977:role/CloudCapitalProviderRole"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "sts:ExternalId": "your-unique-external-id-here"
        }
      }
    }
  ]
}
```

## Example Terraform Usage

```hcl
# terraform.tfvars
provider_bus_arn = "arn:aws:events:us-east-1:874962954977:event-bus/cloudcapital-test-event-bus"
tenant_monitored_role_arn = "arn:aws:iam::123456789012:role/CloudCapitalMonitoringRole"
```

```bash
terraform init
terraform plan
terraform apply
```

## Security Notes

- The external ID provides an additional layer of security beyond just the role ARN
- Only CloudCapital can assume your role with the correct external ID
- EventBridge rules only forward events related to your specific role
- All communication is encrypted and authenticated

## Support

For questions or issues with the setup process, contact CloudCapital support.
