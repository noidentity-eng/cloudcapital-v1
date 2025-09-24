#!/bin/bash
# Debug config smoke test script

set -e

PROVIDER_URL="${PROVIDER_URL:-http://bff-test-alb-550886224.us-east-1.elb.amazonaws.com/provider}"

echo "Testing debug config endpoint..."
curl -s "${PROVIDER_URL}/_debug/config" | jq .

echo "Debug config test completed successfully!"
