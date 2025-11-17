provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "KeyGuardian"
      ManagedBy   = "Terraform"
      Environment = var.environment
    }
  }
}

