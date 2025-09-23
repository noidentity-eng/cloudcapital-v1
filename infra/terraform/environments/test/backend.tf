terraform {
  backend "s3" {
    bucket         = "tf-cloudcapital-test"
    key            = "test/terraform.tfstate"
    region         = "us-east-1"
    profile        = "cloudcapital-test"
    encrypt        = true
    dynamodb_table = "tf-cloudcapital-test-locks"
  }
}













