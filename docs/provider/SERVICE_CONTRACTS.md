# AWS Provider Service Contracts

## GET /overview/basic

**Purpose**: Basic cost overview with month-to-date, forecast, and month-over-month change.

**Response**:

```json
{
  "mtd": 1234.56,
  "forecast_eom": 4567.89,
  "mom_delta_pct": -12.5,
  "last_updated_utc": "2024-01-15T14:30:00Z"
}
```

**Rules**:

- `mtd`: Month-to-date cost excluding credits, refunds, and RI upfront payments
- `forecast_eom`: End-of-month forecast using Cost Explorer forecasting
- `mom_delta_pct`: Percentage change vs same day last month (negative = decrease)
- `last_updated_utc`: ISO 8601 UTC timestamp of data refresh

## GET /alerts/rolling

**Purpose**: Rolling window of cost alerts and anomalies.

**Response**:

```json
[
  {
    "type": "FT",
    "service": "Amazon EC2",
    "amount": 234.56,
    "pct": 15.2,
    "detail": "First-time charge detected for m5.large instances",
    "first_seen_utc": "2024-01-15T09:15:00Z"
  },
  {
    "type": "ANOM",
    "service": "Amazon S3",
    "amount": 89.12,
    "detail": "Unusual spike in data transfer costs",
    "first_seen_utc": "2024-01-14T16:45:00Z"
  }
]
```

**Rules**:

- `type`: "FT" (First Time) or "ANOM" (Anomaly)
- `amount`: Cost impact in USD
- `pct`: Optional percentage of total spend (for FT charges)
- `detail`: Human-readable description
- `first_seen_utc`: When the alert was first detected

## GET /costs/top-services?limit=3

**Purpose**: Top spending services with trends and sparkline data.

**Response**:

```json
[
  {
    "service": "Amazon EC2",
    "mtd": 1234.56,
    "slm_delta_pct": 8.3,
    "sparkline": [
      45.2, 52.1, 48.7, 51.3, 49.8, 53.2, 47.9, 50.1, 52.8, 49.5, 51.7, 48.3,
      50.9, 49.2
    ]
  },
  {
    "service": "Amazon S3",
    "mtd": 567.89,
    "slm_delta_pct": -5.1,
    "sparkline": [
      23.4, 25.1, 24.8, 26.3, 25.7, 24.9, 25.5, 26.1, 25.3, 24.7, 25.9, 25.2,
      24.8, 25.6
    ]
  },
  {
    "service": "Amazon RDS",
    "mtd": 234.12,
    "slm_delta_pct": 12.7,
    "sparkline": [
      18.9, 19.5, 20.1, 19.8, 20.3, 19.7, 20.0, 19.6, 20.2, 19.9, 20.1, 19.8,
      20.0, 19.7
    ]
  }
]
```

**Rules**:

- `mtd`: Month-to-date cost excluding credits/refunds/RI upfront
- `slm_delta_pct`: Percentage change vs same day last month
- `sparkline`: 14-day daily cost array, padded with zeros if needed
- Sparkline values clamped to 95th percentile to prevent outliers
- Last value (index 13) flagged as "end-dot" for UI rendering

## GET /costs/hotspot

**Purpose**: Identify the biggest cost driver or anomaly.

**Response** (when hotspot detected):

```json
{
  "label": "EC2 m5.large instances in us-east-1",
  "delta_abs": 234.56,
  "delta_pct": 18.7,
  "window": "WoW"
}
```

**Response** (no hotspot):

```json
null
```

**Rules**:

- `label`: Human-readable description of the hotspot
- `delta_abs`: Absolute cost change in USD
- `delta_pct`: Percentage change
- `window`: "WoW" (Week over Week) or "MoM" (Month over Month)
- Returns `null` if no significant hotspot detected (>10% change threshold)

## GET /hygiene/quickwins

**Purpose**: Cost optimization opportunities and hygiene metrics.

**Response**:

```json
{
  "idle_ec2": {
    "count": 12,
    "est_monthly": 456.78
  },
  "idle_rds": {
    "count": 3,
    "est_monthly": 123.45
  },
  "unattached_ebs": {
    "count": 8,
    "est_monthly": 67.89
  },
  "tag_hygiene": {
    "tagged_pct": 78.5,
    "untagged_spend": 234.56
  }
}
```

**Rules**:

- `idle_ec2`: EC2 instances with <5% CPU utilization for 7+ days
- `idle_rds`: RDS instances with <10% CPU utilization for 7+ days (optional)
- `unattached_ebs`: EBS volumes not attached to any instance
- `tag_hygiene`: Percentage of resources with proper tags
- `untagged_spend`: Monthly cost of untagged resources
- All monetary values in USD

## Common Response Rules

### Data Exclusions

- **Credits**: AWS credits and promotional credits excluded from all cost calculations
- **Refunds**: Refunded amounts excluded from MTD and trend calculations
- **RI Upfront**: Reserved Instance upfront payments excluded from monthly costs
- **Taxes**: AWS taxes included in all cost calculations

### Time Calculations

- **MTD**: First day of current month to current date
- **Same Day Last Month**: Same day index in previous month (e.g., 15th to 15th)
- **Sparkline**: 14-day rolling window ending yesterday
- **All timestamps**: ISO 8601 UTC format

### Error Responses

```json
{
  "error": "TENANT_NOT_CONFIGURED",
  "detail": "Tenant configuration not found in DynamoDB",
  "timestamp": "2024-01-15T14:30:00Z"
}
```

### Caching Headers

- **Cache-Control**: `public, max-age=900` (15 minutes)
- **X-Cache-Status**: `HIT`, `MISS`, or `BYPASS`
- **X-Data-Age**: Seconds since data was last refreshed
