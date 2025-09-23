#!/usr/bin/env bash
set -euo pipefail

# Usage: ./buildx-bff-arm64.sh <ECR_URI>
# Example: ./buildx-bff-arm64.sh 874962954977.dkr.ecr.us-east-1.amazonaws.com/cloudcapital-bff-test

ECR_URI="$1"                            # 8749....dkr.ecr.us-east-1.amazonaws.com/cloudcapital-bff-test
GIT_SHA=$(git rev-parse --short=12 HEAD)
TAG="${GIT_SHA}-arm64"

# Ensure buildx is available
docker buildx create --use >/dev/null 2>&1 || true

# Build and push the image from the project root
docker buildx build \
  --platform linux/arm64 \
  -t "$ECR_URI:$TAG" \
  -t "$ECR_URI:latest-arm64" \
  -f apps/bff/Dockerfile \
  --build-arg APP_VERSION="$GIT_SHA" \
  --no-cache \
  --push \
  apps/bff/

echo "$TAG"