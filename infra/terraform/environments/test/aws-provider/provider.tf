provider "aws" {
  region  = var.aws_region
  profile = "cloudcapital-test"
}

data "aws_vpc" "vpc" {
  id = var.vpc_id
}

# ECS Cluster
resource "aws_ecs_cluster" "this" {
  name = var.ecs_cluster_name
}