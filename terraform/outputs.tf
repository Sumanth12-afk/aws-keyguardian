output "lambda_event_handler_arn" {
  description = "ARN of the event handler Lambda function"
  value       = aws_lambda_function.key_event_handler.arn
}

output "lambda_cleanup_handler_arn" {
  description = "ARN of the cleanup handler Lambda function"
  value       = aws_lambda_function.key_cleanup_handler.arn
}

output "dynamodb_table_name" {
  description = "Name of the DynamoDB audit log table"
  value       = aws_dynamodb_table.audit_log.name
}

output "dynamodb_table_arn" {
  description = "ARN of the DynamoDB audit log table"
  value       = aws_dynamodb_table.audit_log.arn
}

output "kms_key_id" {
  description = "KMS key ID for encryption"
  value       = aws_kms_key.keyguardian.key_id
}

output "kms_key_arn" {
  description = "KMS key ARN for encryption"
  value       = aws_kms_key.keyguardian.arn
}

output "secrets_manager_secret_arn" {
  description = "ARN of the Secrets Manager secret for Gmail password"
  value       = data.aws_secretsmanager_secret.gmail_password.arn
}

output "eventbridge_rule_arn" {
  description = "ARN of the EventBridge rule for key pair creation"
  value       = aws_cloudwatch_event_rule.key_pair_created.arn
}

