# CloudCapital AWS Provider

AWS Cost Explorer integration service for CloudCapital platform.

## Features

- Live AWS Cost Explorer integration
- 15-minute cached responses with jitter
- Minimal IAM permissions (ce:GetCostAndUsage, ce:GetCostForecast)
- FastAPI REST API

## Required IAM Permissions

The service requires the following IAM permissions:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["ce:GetCostAndUsage", "ce:GetCostForecast"],
      "Resource": "*"
    }
  ]
}
```

## Environment Variables

See `.env.test` for TEST environment configuration.

## Local Development

1. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

2. Set up AWS credentials:

   ```bash
   export AWS_PROFILE=cloudcapital-test
   ```

3. Run the service:
   ```bash
   make run
   ```

## Docker

Build and run with Docker:

```bash
make build
make run-docker
```

## Deployment

Push to ECR:

```bash
make push
```

## API Endpoints

- `GET /healthz` - Health check
- `GET /overview/basic` - Get basic cost overview (MTD, Projected EOM, Top Service)

## Caching

- Responses are cached for 15 minutes ± 2 minutes jitter
- Cache prevents excessive Cost Explorer API calls
- In-memory cache (Redis can be added later for distributed caching)














