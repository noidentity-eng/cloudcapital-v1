terraform {
  backend "s3" {
    bucket         = "tf-cloudcapital-prod"
    key            = "prod/terraform.tfstate"
    region         = "us-east-1"
    profile        = "cloudcapital-prod"
    encrypt        = true
    dynamodb_table = "tf-cloudcapital-prod-locks"
  }
}













