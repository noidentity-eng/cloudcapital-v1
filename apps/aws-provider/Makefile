.PHONY: build push run test clean

# Configuration
IMAGE_NAME = aws-provider-test
TAG = v0.1.25-debug
REGISTRY = 874962954977.dkr.ecr.us-east-1.amazonaws.com
FULL_IMAGE = $(REGISTRY)/$(IMAGE_NAME):$(TAG)

# Build the Docker image
build:
	docker build -t $(IMAGE_NAME):$(TAG) .

# Tag and push to ECR
push: build
	aws ecr get-login-password --region us-east-1 --profile cloudcapital-test | docker login --username AWS --password-stdin $(REGISTRY)
	docker tag $(IMAGE_NAME):$(TAG) $(FULL_IMAGE)
	docker push $(FULL_IMAGE)

# Run locally
run:
	python -m app.main

# Run with Docker
run-docker: build
	docker run -p 8081:8081 --env-file .env.test $(IMAGE_NAME):$(TAG)

# Test
test:
	python -m pytest tests/ -v

# Clean up
clean:
	docker rmi $(IMAGE_NAME):$(TAG) || true
	docker rmi $(FULL_IMAGE) || true














