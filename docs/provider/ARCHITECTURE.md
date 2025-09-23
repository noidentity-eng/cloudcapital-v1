# AWS Provider Architecture

## System Flow

```
┌─────────────┐    ┌─────────────┐    ┌─────────────────┐
│   Widget    │───▶│     BFF     │───▶│  aws-provider   │
│  (Tauri)    │    │  (FastAPI)  │    │   (FastAPI)     │
└─────────────┘    └─────────────┘    └─────────────────┘
                           │                    │
                           │                    ▼
                           │            ┌─────────────────┐
                           │            │   DynamoDB      │
                           │            │  (Tenant Config)│
                           │            └─────────────────┘
                           │                    │
                           │                    ▼
                           │            ┌─────────────────┐
                           │            │   AWS STS       │
                           │            │ AssumeRole +    │
                           │            │ ExternalId      │
                           │            └─────────────────┘
                           │                    │
                           │                    ▼
                           │            ┌─────────────────┐
                           │            │ Cost Explorer   │
                           │            │ (Data Source)   │
                           │            └─────────────────┘
```

## Multi-Tenant Security

- **Per-tenant STS AssumeRole**: Each tenant has dedicated IAM role with ExternalId
- **Role ARN Pattern**: `arn:aws:iam::{account}:role/cloudcapital-tenant-{tenant_id}`
- **ExternalId**: Cryptographically secure random string per tenant
- **Session Caching**: 1-hour TTL for assumed role sessions
- **Cross-account Access**: Support for customer AWS accounts

## Data Sources

### MVP: Cost Explorer Only

- **Primary**: AWS Cost Explorer API
- **Fallback**: None (fail fast for missing permissions)
- **Future**: Cost and Usage Reports (CUR) via Athena

### Cost Explorer Integration

- **Permissions**: `ce:GetCostAndUsage`, `ce:GetCostForecast`
- **Rate Limits**: 20 requests/second per account
- **Data Latency**: 24-48 hours for complete data
- **Granularity**: Daily for trends, Monthly for summaries

## Caching Strategy

### Tier 1: In-Memory LRU Cache

- **Scope**: Per-container process
- **TTL**: 15 minutes ± 2 minutes jitter
- **Size**: 1000 entries max
- **Use Case**: Hot data, frequent requests

### Tier 2: DynamoDB CachedCost Table

- **TTL**: 5-48 hours based on data type
- **Partition Key**: `tenant_id#endpoint#params_hash`
- **Sort Key**: `timestamp`
- **Use Case**: Cross-container sharing, longer retention

### Cache Invalidation

- **Time-based**: TTL expiration
- **Event-based**: Tenant config changes
- **Manual**: Admin-triggered cache clear

## Performance Targets

### Latency Budgets

- **Cold Start**: <600ms (no cache hit)
- **Warm Request**: <400ms (cache hit or fresh data)
- **Cache Hit**: <50ms (in-memory only)

### Availability

- **Target**: 99.9% uptime
- **Error Rate**: <0.1% 5xx errors
- **Recovery**: <5 minutes for service restart

## Infrastructure

### ECS Fargate ARM64

- **Architecture**: ARM64 for cost optimization
- **Task Size**: 0.5 vCPU, 1 GB RAM (start)
- **Scaling**: Auto-scale based on CPU/memory
- **Networking**: Private subnets only

### Load Balancing

- **Type**: Internal Application Load Balancer
- **Health Checks**: `/healthz` endpoint
- **Target Groups**: Stable + Canary for blue-green
- **SSL**: Internal only (no public access)

### Security

- **Network**: Private subnets, no public IPs
- **IAM**: Least privilege task role
- **Secrets**: AWS Secrets Manager for sensitive config
- **Logging**: CloudWatch Logs with structured JSON

## Authentication & Authorization

### BFF ↔ Provider

- **Method**: Internal service-to-service
- **Headers**: `X-Tenant-Id` for tenant identification
- **Validation**: Tenant ID must exist in DynamoDB
- **Rate Limiting**: Per-tenant request limits

### Provider ↔ AWS

- **Method**: STS AssumeRole with ExternalId
- **Session**: Temporary credentials (1 hour TTL)
- **Permissions**: Cost Explorer read-only
- **Audit**: CloudTrail for all API calls

## Monitoring & Observability

### Metrics

- **Business**: Request count, latency, error rate per tenant
- **Infrastructure**: CPU, memory, network utilization
- **AWS**: Cost Explorer API call counts and errors

### Logging

- **Format**: Structured JSON with correlation IDs
- **Levels**: ERROR, WARN, INFO, DEBUG
- **Retention**: 14 days in CloudWatch Logs

### Alerting

- **Critical**: Service down, high error rate
- **Warning**: High latency, cache miss rate
- **Info**: Deployment events, tenant additions
