variable "aws_region" {
  description = "AWS region for resources"
  type        = string
  default     = "ap-south-1"
}

variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "prod"
}

variable "project_name" {
  description = "Project name prefix for resources"
  type        = string
  default     = "keyguardian"
}

variable "key_expiry_days" {
  description = "Number of days before key pairs are considered expired"
  type        = number
  default     = 90
}

variable "gmail_user" {
  description = "Gmail address for sending alerts"
  type        = string
  sensitive   = true
}

variable "gmail_password_secret_name" {
  description = "Name of the secret in Secrets Manager containing Gmail app password"
  type        = string
  default     = "keyguardian/gmail-password"
}

variable "alert_receiver" {
  description = "Email address to receive security alerts"
  type        = string
}

variable "kms_key_alias" {
  description = "KMS key alias for encryption"
  type        = string
  default     = "alias/keyguardian"
}

variable "secrets_prefix" {
  description = "Prefix for Secrets Manager secret names"
  type        = string
  default     = "keyguardian/ec2/"
}

variable "table_name" {
  description = "DynamoDB table name for audit logs"
  type        = string
  default     = "keyguardian-audit-log"
}

variable "key_naming_pattern" {
  description = "Regex pattern for key pair naming convention"
  type        = string
  default     = "^[a-z]+-[a-z]+-[a-z]+-keypair$"
}

variable "required_tags" {
  description = "Required tags for EC2 key pairs"
  type        = list(string)
  default     = ["Environment", "Team", "Owner"]
}

variable "cleanup_schedule" {
  description = "EventBridge cron expression for cleanup job"
  type        = string
  default     = "cron(0 2 * * ? *)" # Daily at 2 AM UTC
}

