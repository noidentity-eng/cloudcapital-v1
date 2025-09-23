# CloudCapital BFF

Backend for Frontend service for CloudCapital platform.

## Features

- JWT validation with AWS Cognito
- Single-device session enforcement
- Entitlement-based access control
- Redis caching layer
- DynamoDB integration
- CORS support for widget

## Environment Variables

See `.env.test` for TEST environment configuration.

## Local Development

1. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

2. Set up environment:

   ```bash
   cp .env.test .env
   # Edit .env with your actual values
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
- `GET /me` - Get current user info
- `GET /entitlements` - Get user entitlements
- `GET /overview/basic` - Get basic cost overview
- `GET /overview/monthly` - Get monthly analysis (requires premium)
- `GET /overview/daily` - Get daily breakdown (requires premium)

## Authentication

All endpoints except `/healthz` require:

- `Authorization: Bearer <cognito_access_token>`
- `X-Device-Id: <device_id>`
- `X-Session-Id: <session_id>` (optional for first call)














