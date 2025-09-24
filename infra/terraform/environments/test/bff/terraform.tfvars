aws_region  = "us-east-1"
vpc_id      = "vpc-00417cd9f71e79e25"
subnet_ids  = ["subnet-0347e84c301f8f1b0","subnet-07b2e7ffa43fdcee7"]
ecs_cluster_name = "cc-ecs-test"

image_repo  = "874962954977.dkr.ecr.us-east-1.amazonaws.com/bff-test"
image_tag   = "v0.1.7"

aws_provider_url = "http://internal-aws-provider-test-alb-251308470.us-east-1.elb.amazonaws.com"
ddb_table_name   = "cloudcapital-core-test"

cognito_region       = "us-east-1"
cognito_user_pool_id = "us-east-1_EYkX2d6mZ"
cognito_app_client_id= "busdae8fd42b0107m6gq8hgm8"

# JWT Configuration
jwt_private_key_ssm_param_name = "/cloudcapital/test/bff/JWT_PRIVATE_KEY_PEM_BASE64"
jwt_kid = "bff-test-stable"
jwt_iss = "https://bff.test.cloudcapital.io"

desired_count_stable = 1
desired_count_canary = 0
alb_canary_weights   = { stable = 100, canary = 0 }