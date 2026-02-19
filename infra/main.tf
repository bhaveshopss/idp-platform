provider "aws" {
  region = "us-east-1"
}

locals {
  cluster_name = "idp-platform-eks"
  environment  = "dev"
}

################################################################################
# VPC
################################################################################
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.0.0"

  name = "idp-vpc"
  cidr = "10.0.0.0/16"

  azs             = ["us-east-1a", "us-east-1b"]
  private_subnets = ["10.0.1.0/24", "10.0.2.0/24"]
  public_subnets  = ["10.0.101.0/24", "10.0.102.0/24"]

  enable_nat_gateway = true
  single_nat_gateway = true
  enable_dns_hostnames = true

  tags = {
    Environment = local.environment
    "kubernetes.io/cluster/${local.cluster_name}" = "shared"
  }
}

################################################################################
# EKS Cluster
################################################################################
module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "19.15.3"

  cluster_name    = local.cluster_name
  cluster_version = "1.27"

  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnets

  cluster_endpoint_public_access = true

  eks_managed_node_groups = {
    main = {
      min_size     = 1
      max_size     = 3
      desired_size = 2

      instance_types = ["t3.medium"]
      capacity_type  = "ON_DEMAND"
    }
  }

  # Allow IRSA
  enable_irsa = true

  tags = {
    Environment = local.environment
  }
}

################################################################################
# RDS Postgres (Backstage Backend)
################################################################################
module "db" {
  source  = "terraform-aws-modules/rds/aws"
  version = "6.0.0"

  identifier = "backstage-db"

  engine               = "postgres"
  engine_version       = "14"
  family               = "postgres14"
  major_engine_version = "14"
  instance_class       = "db.t3.micro"

  allocated_storage     = 20
  max_allocated_storage = 100

  db_name  = "backstage_app"
  username = "postgres"
  port     = 5432

  subnet_ids             = module.vpc.private_subnets
  vpc_security_group_ids = [module.vpc.default_security_group_id] # Should use dedicated SG in prod

  skip_final_snapshot = true
  deletion_protection = false # For demo
}

################################################################################
# S3 Bucket (Terraform State & Logs)
################################################################################
resource "aws_s3_bucket" "idp_artifacts" {
  bucket = "idp-platform-artifacts-${random_id.suffix.hex}"
  
  tags = {
    Name        = "IDP Artifacts"
    Environment = local.environment
  }
}

resource "random_id" "suffix" {
  byte_length = 4
}

################################################################################
# IRSA: IAM Role for Service Accounts (AI Agent -> CloudWatch)
################################################################################
module "ai_agent_irsa_role" {
  source  = "terraform-aws-modules/iam/aws//modules/iam-role-for-service-accounts-eks"
  version = "~> 5.0"

  role_name = "ai-agent-cloudwatch-reader"

  role_policy_arns = {
    CloudWatchReadOnly = "arn:aws:iam::aws:policy/CloudWatchReadOnlyAccess"
  }

  oidc_providers = {
    main = {
      provider_arn               = module.eks.oidc_provider_arn
      namespace_service_accounts = ["default:ai-agent-sa"]
    }
  }
}

################################################################################
# Outputs
################################################################################
output "cluster_endpoint" {
  value = module.eks.cluster_endpoint
}

output "db_endpoint" {
  value = module.db.db_instance_endpoint
}

output "ai_agent_role_arn" {
  value = module.ai_agent_irsa_role.iam_role_arn
}
