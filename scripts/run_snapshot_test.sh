#!/usr/bin/env bash
set -euo pipefail
BFF_ALB_DNS="bff-test-alb-550886224.us-east-1.elb.amazonaws.com"
HOST_HEADER="bff.test.cloudcapital.io"
TENANT_ID="${TENANT_ID:-tenant-941377115419}"
AWS_ACCOUNT_ID="941377115419"
TENANT_ROLE_NAME="${TENANT_ROLE_NAME:-CloudCapitalMonitoredRole}"
TENANT_ROLE_ARN="arn:aws:iam::${AWS_ACCOUNT_ID}:role/${TENANT_ROLE_NAME}"
BFF_JWT="${BFF_JWT:-<PASTE_VALID_BFF_JWT>}"

if [[ "$BFF_JWT" == "<PASTE_VALID_BFF_JWT>" ]]; then echo "Set BFF_JWT"; exit 1; fi

BASE="https://${BFF_ALB_DNS}"

echo "== Ensure ExternalId exists =="
curl --http2 --insecure -sS -X POST \
  "${BASE}/tenants/${TENANT_ID}/external-id?aws_account_id=${AWS_ACCOUNT_ID}&role_arn=${TENANT_ROLE_ARN}" \
  -H "Host: ${HOST_HEADER}" -H "Authorization: Bearer ${BFF_JWT}" | jq . > /tmp/tenant_external_id.json
echo "-> /tmp/tenant_external_id.json"

echo "== Snapshot =="
curl --http2 --insecure -sS \
  "${BASE}/snapshot/${TENANT_ID}?aws_account_id=${AWS_ACCOUNT_ID}&role_arn=${TENANT_ROLE_ARN}" \
  -H "Host: ${HOST_HEADER}" -H "Authorization: Bearer ${BFF_JWT}" | jq . > /tmp/snapshot.json
echo "-> /tmp/snapshot.json"
