#!/usr/bin/env bash
set -euo pipefail
AWS_PROFILE="${AWS_PROFILE:-cloudcapital-test}"
AWS_REGION="${AWS_REGION:-us-east-1}"
COGNITO_DIR="infra/terraform/environments/test/cognito"

OUT_JSON="$(terraform -chdir="${COGNITO_DIR}" output -json)"
CLIENT_ID=$(echo "$OUT_JSON" | jq -r '.user_pool_client_id.value')
POOL_ID=$(echo "$OUT_JSON" | jq -r '.user_pool_id.value')
DOMAIN=$(echo "$OUT_JSON" | jq -r '.hosted_domain.value')
AUTH_URL=$(echo "$OUT_JSON" | jq -r '.authorize_url.value')

echo "🔍 Validating Cognito client (no secret expected)..."
aws cognito-idp describe-user-pool-client \
  --user-pool-id "$POOL_ID" --client-id "$CLIENT_ID" \
  --region "$AWS_REGION" --profile "$AWS_PROFILE" \
  --query 'UserPoolClient.GenerateSecret' --output text

echo "🌐 Hitting Hosted UI authorize endpoint..."
curl -sS -o /dev/null -w "%{http_code}\n" "$AUTH_URL"
echo "✅ Test done."