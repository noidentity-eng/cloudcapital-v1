#!/bin/bash

# CloudCapital BFF curl helpers for HTTP/2 and Host header override
# Usage: source scripts/curl_helpers.sh

# Common curl flags for HTTP/2 and Host override
export CURL_HTTP2_FLAGS="--http2"
export CURL_HOST_OVERRIDE="--header 'Host: bff.test.cloudcapital.io'"
export CURL_VERIFY_OFF="--insecure"

# BFF base URL
export BFF_BASE_URL="https://bff-test-alb-550886224.us-east-1.elb.amazonaws.com"

# Common curl command with all flags
export CURL_BFF="curl -s $CURL_HTTP2_FLAGS $CURL_HOST_OVERRIDE $CURL_VERIFY_OFF"

# Helper functions
curl_bff_get() {
    local endpoint="$1"
    local auth_header="$2"
    if [ -n "$auth_header" ]; then
        $CURL_BFF --header "Authorization: $auth_header" "$BFF_BASE_URL$endpoint"
    else
        $CURL_BFF "$BFF_BASE_URL$endpoint"
    fi
}

curl_bff_post() {
    local endpoint="$1"
    local auth_header="$2"
    local data="$3"
    if [ -n "$data" ]; then
        $CURL_BFF --header "Authorization: $auth_header" --header "Content-Type: application/json" --data "$data" "$BFF_BASE_URL$endpoint"
    else
        $CURL_BFF --header "Authorization: $auth_header" --header "Content-Type: application/json" "$BFF_BASE_URL$endpoint"
    fi
}

# Example usage:
# source scripts/curl_helpers.sh
# curl_bff_get "/healthz"
# curl_bff_get "/tenants/tenant-acme" "Bearer <jwt-token>"
# curl_bff_post "/tenants/tenant-acme/external-id" "Bearer <jwt-token>" '{"aws_account_id":"123456789012","role_arn":"arn:aws:iam::123456789012:role/TestRole"}'
