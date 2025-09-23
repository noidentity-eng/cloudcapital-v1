# BFF Deployment Guide

## Environment Variables

**Required:**

- `BFF_ENV=test|prod` - Environment identifier
- `AWS_PROVIDER_URL=https://internal-aws-provider-test-alb-xxx.us-east-1.elb.amazonaws.com` - Provider ALB URL
- `REDIS_URL=redis://bff-redis-test.xxx.cache.amazonaws.com:6379` - Redis cluster endpoint
- `JWT_PRIVATE_KEY` - RS256 private key for signing JWTs
- `JWT_PUBLIC_KEY` - RS256 public key for JWKs endpoint
- `JWT_KID=key-1` - Key identifier for JWKs rotation

**Optional:**

- `LOG_LEVEL=INFO` - Logging level (DEBUG, INFO, WARN, ERROR)
- `PORT=8080` - Service port
- `CACHE_TTL_OVERRIDE=900` - Override default cache TTL (seconds)
- `PROVIDER_TIMEOUT=350` - Provider request timeout (ms)
- `PROVIDER_REFRESH_TIMEOUT=1500` - Refresh request timeout (ms)

## Security Groups

**BFF Egress Rules:**

- Port 443 to Provider ALB Security Group (HTTPS)
- Port 6379 to Redis Security Group (Redis)
- Port 443 to AWS APIs (ECR, Secrets Manager)

**BFF Ingress Rules:**

- Port 8080 from ALB Security Group (HTTP)
- Port 8080 from VPC CIDR (internal health checks)

## Health Check Configuration

**Endpoint:** `/healthz`
**Interval:** 30 seconds
**Timeout:** 5 seconds
**Healthy Threshold:** 2 consecutive successes
**Unhealthy Threshold:** 3 consecutive failures
**Grace Period:** 60 seconds

**Health Check Response:**

```json
{
  "status": "healthy",
  "service": "bff",
  "version": "1.0.0",
  "dependencies": {
    "provider": "healthy",
    "redis": "healthy"
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

## Logging Configuration

**Structured Logging Fields:**

- `timestamp` - ISO 8601 timestamp
- `level` - Log level (INFO, WARN, ERROR)
- `service` - Service name (bff)
- `request_id` - Unique request identifier
- `user_id` - Authenticated user ID
- `tenant_id` - Tenant identifier
- `endpoint` - API endpoint called
- `method` - HTTP method
- `status_code` - HTTP response status
- `duration_ms` - Request duration
- `provider_duration_ms` - Provider call duration
- `cache_hit` - Boolean cache hit indicator

**Log Destinations:**

- CloudWatch Logs: `/aws/ecs/bff-test`
- Structured JSON format for parsing
- Log retention: 30 days

## ECS Task Configuration

**Task Definition:**

- CPU: 0.5 vCPU
- Memory: 1GB
- Platform: FARGATE
- Architecture: ARM64

**Container:**

- Image: `874962954977.dkr.ecr.us-east-1.amazonaws.com/bff-test:latest`
- Port: 8080
- Health check: `/healthz` endpoint
- Log driver: awslogs

**Networking:**

- Network mode: awsvpc
- Subnets: Private subnets only
- Security groups: BFF security group
- Assign public IP: false

## Monitoring & Metrics

**CloudWatch Metrics:**

- Request count by endpoint
- Response time percentiles (p50, p95, p99)
- Error rate by status code
- Cache hit ratio
- Provider call duration

**Alarms:**

- High error rate (>5% 5xx responses)
- High latency (>1s p95 response time)
- Health check failures
- Provider connectivity issues
