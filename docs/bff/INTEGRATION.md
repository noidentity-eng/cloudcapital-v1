# BFF Provider Integration

## Endpoint Mapping

| BFF Endpoint          | Provider Endpoint             | Method | Headers                                      | Timeout |
| --------------------- | ----------------------------- | ------ | -------------------------------------------- | ------- |
| `/overview/basic`     | `/overview/basic`             | GET    | `x-tenant-id`, `Authorization: Bearer {jwt}` | 350ms   |
| `/alerts/rolling`     | `/alerts/rolling`             | GET    | `x-tenant-id`, `Authorization: Bearer {jwt}` | 350ms   |
| `/costs/top-services` | `/costs/top-services?limit=3` | GET    | `x-tenant-id`, `Authorization: Bearer {jwt}` | 350ms   |
| `/costs/hotspot`      | `/costs/hotspot`              | GET    | `x-tenant-id`, `Authorization: Bearer {jwt}` | 350ms   |
| `/hygiene/quickwins`  | `/hygiene/quickwins`          | GET    | `x-tenant-id`, `Authorization: Bearer {jwt}` | 350ms   |

## Header Rules

**Required Headers:**

- `Authorization: Bearer {jwt}` - JWT signed by BFF with tenant_id claim
- `x-tenant-id: {tenant_id}` - Must match JWT tenant_id claim
- `Content-Type: application/json` - For all requests

**Optional Headers:**

- `x-request-id: {uuid}` - For request tracing
- `x-user-id: {user_id}` - For audit logging

## Error Mapping

| Provider Status | BFF Response | Action                                   |
| --------------- | ------------ | ---------------------------------------- |
| 200             | 200          | Return provider response                 |
| 401             | 401          | Bubble up (invalid JWT)                  |
| 403             | 403          | Bubble up (tenant not allowed)           |
| 404             | 404          | Bubble up (endpoint not found)           |
| 429             | 429          | No retry, return cached if available     |
| 5xx             | 5xx          | Retry once, then fallback to cache       |
| Timeout         | 504          | Return cached data with `degraded: true` |

## JWT Claims Structure

```json
{
  "iss": "cloudcapital-bff",
  "aud": "cloudcapital-provider",
  "sub": "user_12345",
  "tenant_id": "tenant_67890",
  "exp": 1640995200,
  "iat": 1640991600,
  "jti": "req_uuid_123"
}
```

## Refresh Parameter

**Usage:** `?refresh=true` forces cache bypass
**Timeout:** Extended to 1.5s for refresh requests
**Behavior:** Provider recomputes data, BFF updates cache
**Fallback:** If refresh times out, return stale cached data

## Health Check

**Endpoint:** `/healthz`
**Response:** `{"status": "healthy", "service": "bff"}`
**Dependencies:** Provider health, Redis connectivity
**Timeout:** 100ms for health check requests
