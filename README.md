# CloudCapital

A cloud cost management platform with a native macOS widget and backend services.

## Architecture

- **Widget**: Tauri v1 macOS app with Cognito authentication
- **BFF**: FastAPI backend with JWT validation and session management
- **Providers**: AWS (live), GCP/Azure (stubbed) cost data providers
- **Infrastructure**: ECS, ALB, DynamoDB, Redis deployed via Terraform

## Quick Start (TEST Environment)

1. **Prerequisites**:

   - AWS CLI configured with `cloudcapital-test` profile
   - Docker installed
   - Node.js 18+ for widget development
   - Terraform 1.0+

2. **Deploy Infrastructure**:

   ```bash
   # Deploy DynamoDB
   make deploy-ddb

   # Deploy AWS Provider
   make deploy-aws-provider

   # Deploy BFF
   make deploy-bff
   ```

3. **Build Widget**:
   ```bash
   cd apps/widget
   npm install
   npm run tauri build
   ```

## Environment

- **Region**: us-east-1
- **Profile**: cloudcapital-test
- **Suffix**: -test for all resources

## Services

### Widget (Tauri)

- Cognito Hosted UI authentication
- Basic Snapshot view with live AWS cost data
- Monthly/Daily tabs (upgrade prompts for basic users)

### BFF (FastAPI)

- JWT validation with Cognito
- Single-device session enforcement
- Entitlement-based access control
- Redis caching layer

### AWS Provider

- Live Cost Explorer integration
- 15-minute cached responses
- Minimal IAM permissions

## Development

Each service has its own README with specific setup instructions.














