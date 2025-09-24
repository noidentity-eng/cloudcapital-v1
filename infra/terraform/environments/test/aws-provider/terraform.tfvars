aws_region  = "us-east-1"
vpc_id      = "vpc-00417cd9f71e79e25"
subnet_ids  = ["subnet-0347e84c301f8f1b0","subnet-07b2e7ffa43fdcee7"]

ecs_cluster_name = "cc-ecs-test"
name_prefix      = "aws-provider-test"

image_repo = "874962954977.dkr.ecr.us-east-1.amazonaws.com/aws-provider-test"
image_tag  = "v0.1.25-debug"

desired_count_stable = 1
desired_count_canary = 0
alb_canary_weights   = { stable = 100, canary = 0 }

# Optional cross-account (leave empty if not used)
# customer_role_arn = "arn:aws:iam::<acct>:role/CloudCapitalCustomerReadOnly"

ddb_table_name = "cloudcapital-core-test"

# JWT Validation
jwt_jwks_url   = "http://bff-test-alb-550886224.us-east-1.elb.amazonaws.com/.well-known/jwks.json"
jwt_audience   = "cloudcapital-provider"
jwt_issuer     = "https://bff.test.cloudcapital.io"