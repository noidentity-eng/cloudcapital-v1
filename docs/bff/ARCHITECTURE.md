# BFF Architecture

## JWT Authentication Flow

**BFF → Provider Authentication:**

- BFF signs JWT with `kid` header for key rotation
- Claims: `{iss: "cloudcapital-bff", aud: "cloudcapital-provider", sub: "user_id", tenant_id: "tenant_123", exp: timestamp}`
- Provider validates JWT using BFF's JWKs endpoint
- Forward `x-tenant-id` header for tenant context

## Request Flow

**Widget → BFF → Provider:**

1. Widget authenticates via Cognito OAuth
2. BFF receives request with user context
3. BFF signs JWT with tenant_id claim
4. BFF forwards to provider with JWT + x-tenant-id header
5. Provider validates JWT and extracts tenant_id

## Timeout & Retry Strategy

**Default Timeout:** 350ms per provider request
**Refresh Timeout:** 1.5s when `?refresh=true` parameter present
**Retry Logic:** Single retry on 5xx errors with 50-150ms exponential backoff
**Circuit Breaker:** Fail fast after consecutive 5xx errors

## Caching Strategy

**BFF Cache:** Redis-based with TTL per endpoint

- `/overview/basic`: 15 minutes
- `/alerts/rolling`: 5 minutes
- `/costs/top-services`: 10 minutes
- `/costs/hotspot`: 30 minutes
- `/hygiene/quickwins`: 60 minutes

**Cache Keys:** `{tenant_id}:{endpoint}:{params_hash}`
**Invalidation:** Manual via admin API or TTL expiry

## Error Handling

**401/403:** Bubble up to Widget (auth issues)
**429:** No retry, return cached data if available
**5xx:** Retry once, then fallback to cached data
**Timeout:** Return cached data with `degraded: true` flag

## Security

**Network:** Private ALB, security groups restrict to BFF subnets
**JWT:** RS256 signing, JWKs rotation support
**Headers:** Validate x-tenant-id matches JWT tenant_id claim
**Rate Limiting:** Per-tenant limits enforced at BFF layer
