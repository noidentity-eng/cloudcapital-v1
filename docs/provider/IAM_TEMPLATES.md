# Customer IAM Role Templates

## Trust Policy Template

Create this trust policy in the customer's AWS account for the tenant role:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::874962954977:role/cloudcapital-aws-provider-test-task-role"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "sts:ExternalId": "{{TENANT_EXTERNAL_ID}}"
        }
      }
    }
  ]
}
```

**Variables to replace:**

- `874962954977`: Your provider account ID
- `{{TENANT_EXTERNAL_ID}}`: Unique ExternalId for this tenant

## Permissions Policy Template

Attach this permissions policy to the tenant role:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "CostExplorerRead",
      "Effect": "Allow",
      "Action": [
        "ce:GetCostAndUsage",
        "ce:GetDimensionValues",
        "ce:GetCostForecast"
      ],
      "Resource": "*"
    },
    {
      "Sid": "DescribeForHygiene",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeInstances",
        "ec2:DescribeVolumes",
        "rds:DescribeDBInstances",
        "logs:DescribeLogGroups",
        "cloudwatch:GetMetricData",
        "tag:GetResources",
        "s3:ListAllMyBuckets",
        "s3:ListBucket"
      ],
      "Resource": "*"
    }
  ]
}
```

## Role Creation Commands

### Using AWS CLI

```bash
# Create the role
aws iam create-role \
  --role-name cloudcapital-tenant-{{TENANT_ID}} \
  --assume-role-policy-document file://trust-policy.json

# Attach the permissions policy
aws iam put-role-policy \
  --role-name cloudcapital-tenant-{{TENANT_ID}} \
  --policy-name CloudCapitalProviderAccess \
  --policy-document file://permissions-policy.json
```

### Using Terraform

```hcl
# Trust Policy
data "aws_iam_policy_document" "tenant_trust_policy" {
  statement {
    effect = "Allow"
    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::874962954977:role/cloudcapital-aws-provider-test-task-role"]
    }
    actions = ["sts:AssumeRole"]
    condition {
      test     = "StringEquals"
      variable = "sts:ExternalId"
      values   = [var.tenant_external_id]
    }
  }
}

# Permissions Policy
data "aws_iam_policy_document" "tenant_permissions_policy" {
  statement {
    sid = "CostExplorerRead"
    effect = "Allow"
    actions = [
      "ce:GetCostAndUsage",
      "ce:GetDimensionValues",
      "ce:GetCostForecast"
    ]
    resources = ["*"]
  }

  statement {
    sid = "DescribeForHygiene"
    effect = "Allow"
    actions = [
      "ec2:DescribeInstances",
      "ec2:DescribeVolumes",
      "rds:DescribeDBInstances",
      "logs:DescribeLogGroups",
      "cloudwatch:GetMetricData",
      "tag:GetResources",
      "s3:ListAllMyBuckets",
      "s3:ListBucket"
    ]
    resources = ["*"]
  }
}

# Create the role
resource "aws_iam_role" "tenant_role" {
  name               = "cloudcapital-tenant-${var.tenant_id}"
  assume_role_policy = data.aws_iam_policy_document.tenant_trust_policy.json
}

# Attach the permissions policy
resource "aws_iam_role_policy" "tenant_permissions" {
  name   = "CloudCapitalProviderAccess"
  role   = aws_iam_role.tenant_role.id
  policy = data.aws_iam_policy_document.tenant_permissions_policy.json
}
```

## Security Considerations

### ExternalId Generation

- Generate cryptographically secure random ExternalId for each tenant
- Store only the Argon2id hash in your provider database
- Never store the plaintext ExternalId

### Role Naming Convention

- Use consistent naming: `cloudcapital-tenant-{tenant_id}`
- Include tenant ID in role name for easy identification
- Use descriptive policy names

### Least Privilege

- Only grant the minimum permissions needed
- Regularly review and audit permissions
- Consider using resource-specific permissions where possible

### Monitoring

- Enable CloudTrail for all AssumeRole operations
- Monitor for unusual access patterns
- Set up alerts for failed AssumeRole attempts

## Testing the Role

### Test AssumeRole

```bash
# Test assuming the role
aws sts assume-role \
  --role-arn "arn:aws:iam::{{CUSTOMER_ACCOUNT}}:role/cloudcapital-tenant-{{TENANT_ID}}" \
  --role-session-name "cloudcapital-{{TENANT_ID}}" \
  --external-id "{{TENANT_EXTERNAL_ID}}"
```

### Test Cost Explorer Access

```bash
# Test Cost Explorer API access
aws ce get-cost-and-usage \
  --time-period Start=2024-01-01,End=2024-01-31 \
  --granularity MONTHLY \
  --metrics BlendedCost
```

## Troubleshooting

### Common Issues

1. **Access Denied on AssumeRole**

   - Check ExternalId matches exactly
   - Verify trust policy allows your provider account
   - Ensure role exists in customer account

2. **Cost Explorer Access Denied**

   - Verify permissions policy is attached
   - Check if Cost Explorer is enabled in customer account
   - Ensure sufficient permissions for CE API

3. **Describe Operations Failing**
   - Check if customer has the required services
   - Verify resource-specific permissions
   - Consider adding resource ARN restrictions

### Debug Commands

```bash
# Check role trust policy
aws iam get-role --role-name cloudcapital-tenant-{{TENANT_ID}}

# Check attached policies
aws iam list-attached-role-policies --role-name cloudcapital-tenant-{{TENANT_ID}}

# Check inline policies
aws iam list-role-policies --role-name cloudcapital-tenant-{{TENANT_ID}}
```
