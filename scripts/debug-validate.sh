#!/bin/bash
# Debug validate smoke test script

set -e

PROVIDER_URL="${PROVIDER_URL:-http://bff-test-alb-550886224.us-east-1.elb.amazonaws.com/provider}"
TENANT_ID="${TENANT_ID:-t_74f844b8-9001-706d-2266-52d5b8883256}"

echo "Testing debug validate endpoint for tenant: $TENANT_ID"
curl -s "${PROVIDER_URL}/_debug/validate/${TENANT_ID}" | jq .

echo "Debug validate test completed successfully!"
