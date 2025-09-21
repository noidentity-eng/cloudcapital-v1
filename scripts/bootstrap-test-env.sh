#!/usr/bin/env bash
set -euo pipefail

# ---------- CONFIG ----------
AWS_PROFILE="${AWS_PROFILE:-cloudcapital-test}"
AWS_REGION="${AWS_REGION:-us-east-1}"

COGNITO_DIR="infra/terraform/environments/test/cognito"
DDB_DIR="infra/terraform/environments/test/ddb"

BFF_ENV_FILE="apps/bff/.env.test"
WIDGET_ENV_FILE="apps/widget/.env.test"

# ---------- PRECHECKS ----------
echo "⏳ Prechecks..."
command -v terraform >/dev/null || { echo "❌ terraform not found"; exit 1; }
command -v aws >/dev/null || { echo "❌ aws CLI not found"; exit 1; }
command -v jq >/dev/null || { echo "❌ jq not found"; exit 1; }

echo "🔐 Using AWS profile: ${AWS_PROFILE}  region: ${AWS_REGION}"
aws sts get-caller-identity --profile "${AWS_PROFILE}" --region "${AWS_REGION}" >/dev/null

# ---------- APPLY COGNITO ----------
echo "🚀 Applying Cognito..."
terraform -chdir="${COGNITO_DIR}" init -upgrade
terraform -chdir="${COGNITO_DIR}" apply -auto-approve \
  -var="aws_region=${AWS_REGION}"

COG_JSON="$(terraform -chdir="${COGNITO_DIR}" output -json)"
USER_POOL_ID=$(echo "$COG_JSON" | jq -r '.user_pool_id.value')
USER_POOL_CLIENT_ID=$(echo "$COG_JSON" | jq -r '.user_pool_client_id.value')
HOSTED_DOMAIN=$(echo "$COG_JSON" | jq -r '.hosted_domain.value')
ISSUER=$(echo "$COG_JSON" | jq -r '.issuer.value')
AUTHORIZE_URL=$(echo "$COG_JSON" | jq -r '.authorize_url.value')

echo "✅ Cognito created: pool=${USER_POOL_ID} client=${USER_POOL_CLIENT_ID}"
echo "🌐 Hosted domain: ${HOSTED_DOMAIN}"

# ---------- APPLY DDB ----------
echo "🚀 Applying DynamoDB..."
terraform -chdir="${DDB_DIR}" init -upgrade
terraform -chdir="${DDB_DIR}" apply -auto-approve \
  -var="aws_region=${AWS_REGION}" \
  -var="table_name=cloudcapital-core-test"

DDB_JSON="$(terraform -chdir="${DDB_DIR}" output -json)"
TABLE_NAME=$(echo "$DDB_JSON" | jq -r '.table_name.value')
echo "✅ DynamoDB table: ${TABLE_NAME}"

# ---------- WRITE ENV FILES ----------
echo "📝 Writing ${BFF_ENV_FILE}"
mkdir -p "$(dirname "${BFF_ENV_FILE}")"
cat > "${BFF_ENV_FILE}" <<EOF
ENV=test
PORT=8080
LOG_LEVEL=INFO

COGNITO_REGION=${AWS_REGION}
COGNITO_USER_POOL_ID=${USER_POOL_ID}
COGNITO_CLIENT_ID=${USER_POOL_CLIENT_ID}
COGNITO_ISSUER=${ISSUER}

REDIS_URL=redis://localhost:6379
REDIS_TTL_ENTITLEMENTS_SEC=300
REDIS_TTL_BASIC_SEC=900

AWS_REGION=${AWS_REGION}
DDB_TABLE=${TABLE_NAME}

# Provider URL to be set after deploy or local run
AWS_PROVIDER_URL=http://localhost:8788
ALLOWED_ORIGINS=http://localhost:*
EOF

echo "📝 Writing ${WIDGET_ENV_FILE}"
mkdir -p "$(dirname "${WIDGET_ENV_FILE}")"
cat > "${WIDGET_ENV_FILE}" <<EOF
COGNITO_DOMAIN=${HOSTED_DOMAIN}
COGNITO_CLIENT_ID=${USER_POOL_CLIENT_ID}
REDIRECT_URI=http://localhost:5317/callback
SCOPES=openid email profile
BFF_BASE_URL=http://localhost:8080
EOF

# ---------- SUMMARY ----------
echo
echo "🎉 Bootstrap complete."
echo "• User Pool ID:        ${USER_POOL_ID}"
echo "• App Client ID:       ${USER_POOL_CLIENT_ID}"
echo "• Hosted Domain:       ${HOSTED_DOMAIN}"
echo "• Issuer:              ${ISSUER}"
echo "• DynamoDB Table:      ${TABLE_NAME}"
echo
echo "🔗 Hosted UI Authorize URL (click to test login):"
echo "   ${AUTHORIZE_URL}"
echo
echo "Next:"
echo " 1) Build & run BFF locally using apps/bff/.env.test"
echo " 2) Build & run aws-provider (use CE API perms on your profile) and point BFF to it"
echo " 3) Build widget (.dmg) and test login + Basic Snapshot"