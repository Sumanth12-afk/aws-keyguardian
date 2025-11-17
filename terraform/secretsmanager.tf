# Reference the existing Secrets Manager secret for Gmail app password
# (Secret was created manually via AWS CLI)
data "aws_secretsmanager_secret" "gmail_password" {
  name = var.gmail_password_secret_name
}

# Note: The secret already exists and was created via AWS CLI
# If you need to update the value:
# aws secretsmanager update-secret \
#   --secret-id keyguardian/gmail-password \
#   --secret-string "your-app-specific-password" \
#   --region ap-south-1

