.PHONY: help build push bootstrap bootstrap-test test-cognito setup-backend migrate-test-state migrate-prod-state copy-test-state deploy-ddb deploy-aws-provider deploy-bff deploy-all clean-ddb clean-aws-provider clean-bff clean-all

# Configuration
AWS_PROFILE = cloudcapital-test
AWS_REGION = us-east-1
IMAGE_TAG = v0.1.0

help: ## Show this help message
	@echo "CloudCapital Deployment Commands"
	@echo "================================"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

build: ## Build all Docker images
	@echo "Building BFF..."
	cd apps/bff && make build
	@echo "Building AWS Provider..."
	cd apps/aws-provider && make build
	@echo "Building GCP Provider..."
	cd apps/gcp-provider && make build
	@echo "Building Azure Provider..."
	cd apps/azure-provider && make build

push: ## Push all images to ECR
	@echo "Pushing BFF..."
	cd apps/bff && make push
	@echo "Pushing AWS Provider..."
	cd apps/aws-provider && make push
	@echo "Pushing GCP Provider..."
	cd apps/gcp-provider && make push
	@echo "Pushing Azure Provider..."
	cd apps/azure-provider && make push

bootstrap: ## Bootstrap test environment (Cognito + DynamoDB)
	@echo "Bootstrapping test environment..."
	./scripts/bootstrap-test-env.sh

bootstrap-test: ## Bootstrap test environment with exact script
	chmod +x scripts/bootstrap-test-env.sh && AWS_PROFILE=cloudcapital-test AWS_REGION=us-east-1 scripts/bootstrap-test-env.sh

test-cognito: ## Test Cognito configuration
	chmod +x scripts/test-cognito.sh && AWS_PROFILE=cloudcapital-test AWS_REGION=us-east-1 scripts/test-cognito.sh

setup-backend: ## Setup S3 backend infrastructure
	chmod +x scripts/setup-terraform-backend.sh && scripts/setup-terraform-backend.sh

migrate-test-state: ## Migrate test environment state to S3
	chmod +x scripts/migrate-terraform-state.sh && scripts/migrate-terraform-state.sh test

migrate-prod-state: ## Migrate prod environment state to S3
	chmod +x scripts/migrate-terraform-state.sh && scripts/migrate-terraform-state.sh prod

copy-test-state: ## Copy existing test state to S3
	chmod +x scripts/copy-test-state-to-s3.sh && AWS_PROFILE=cloudcapital-test scripts/copy-test-state-to-s3.sh

deploy-ddb: ## Deploy DynamoDB table
	@echo "Deploying DynamoDB table..."
	cd infra/terraform/environments/test/ddb && \
	terraform init && \
	terraform plan && \
	terraform apply -auto-approve

deploy-aws-provider: ## Deploy AWS provider service
	@echo "Deploying AWS provider..."
	cd infra/terraform/environments/test/aws-provider && \
	terraform init && \
	terraform plan -var="image_tag=$(IMAGE_TAG)" && \
	terraform apply -auto-approve -var="image_tag=$(IMAGE_TAG)"

deploy-bff: ## Deploy BFF service
	@echo "Deploying BFF service..."
	cd infra/terraform/environments/test/bff && \
	terraform init && \
	terraform plan -var="image_tag=$(IMAGE_TAG)" && \
	terraform apply -auto-approve -var="image_tag=$(IMAGE_TAG)"

deploy-all: deploy-ddb deploy-aws-provider deploy-bff ## Deploy all services

clean-cognito: ## Clean up Cognito resources
	@echo "Cleaning up Cognito..."
	cd infra/terraform/environments/test/cognito && \
	terraform destroy -auto-approve

clean-ddb: ## Clean up DynamoDB resources
	@echo "Cleaning up DynamoDB..."
	cd infra/terraform/environments/test/ddb && \
	terraform destroy -auto-approve

clean-aws-provider: ## Clean up AWS provider resources
	@echo "Cleaning up AWS provider..."
	cd infra/terraform/environments/test/aws-provider && \
	terraform destroy -auto-approve

clean-bff: ## Clean up BFF resources
	@echo "Cleaning up BFF..."
	cd infra/terraform/environments/test/bff && \
	terraform destroy -auto-approve

clean-all: clean-bff clean-aws-provider clean-ddb clean-cognito ## Clean up all resources

# Widget build commands
build-widget: ## Build Tauri widget
	@echo "Building Tauri widget..."
	cd apps/widget && npm install && npm run tauri build

# Development commands
dev-bff: ## Run BFF locally
	cd apps/bff && make run

dev-aws-provider: ## Run AWS provider locally
	cd apps/aws-provider && make run

dev-gcp-provider: ## Run GCP provider locally
	cd apps/gcp-provider && make run

dev-azure-provider: ## Run Azure provider locally
	cd apps/azure-provider && make run

# Status commands
status: ## Show deployment status
	@echo "Checking Cognito status..."
	cd infra/terraform/environments/test/cognito && terraform output
	@echo ""
	@echo "Checking DynamoDB status..."
	cd infra/terraform/environments/test/ddb && terraform output
	@echo ""
	@echo "Checking AWS provider status..."
	cd infra/terraform/environments/test/aws-provider && terraform output
	@echo ""
	@echo "Checking BFF status..."
	cd infra/terraform/environments/test/bff && terraform output
