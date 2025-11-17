# KeyGuardian Configuration Guide

This guide explains what needs to be configured in Terraform variables and AWS Secrets Manager.

## 🔐 Secrets Overview

KeyGuardian uses **two types of secrets**:

1. **Terraform Variables** (`terraform.tfvars`) - Non-sensitive configuration
2. **AWS Secrets Manager** - Sensitive credentials (Gmail password)

---

## 📝 Terraform Variables (`terraform.tfvars`)

Create `terraform/terraform.tfvars` from the example file:

```bash
cp terraform/terraform.tfvars.example terraform/terraform.tfvars
```

### Required Variables (Must Change)

These **MUST** be customized for your environment:

```hcl
# Your Gmail address (the one you'll use to send alerts)
gmail_user = "your-email@gmail.com"

# Email address where alerts will be sent
alert_receiver = "security-team@example.com"

# AWS region where you'll deploy
aws_region = "ap-south-1"
```

### Optional Variables (Can Use Defaults or Customize)

```hcl
# Environment name (used for tagging)
environment = "prod"  # or "dev", "staging"

# Project name prefix (used in resource names)
project_name = "keyguardian"

# Days before key pairs expire (default: 90)
key_expiry_days = 90

# Secrets Manager secret name for Gmail password
# (Must match what you create in Secrets Manager)
gmail_password_secret_name = "keyguardian/gmail-password"

# KMS key alias
kms_key_alias = "alias/keyguardian"

# Secrets Manager prefix for EC2 private keys
secrets_prefix = "keyguardian/ec2/"

# DynamoDB table name
table_name = "keyguardian-audit-log"

# Key naming pattern (regex)
# Default: <env>-<team>-<user>-keypair (e.g., prod-devops-john-keypair)
key_naming_pattern = "^[a-z]+-[a-z]+-[a-z]+-keypair$"

# Required tags (comma-separated list)
# Note: EC2 key pairs don't support tags, so this validates naming convention
required_tags = ["Environment", "Team", "Owner"]

# Cleanup schedule (EventBridge cron expression)
# Default: Daily at 2 AM UTC
cleanup_schedule = "cron(0 2 * * ? *)"
```

### Example `terraform.tfvars`

```hcl
# ============================================
# REQUIRED - Change These Values
# ============================================
aws_region      = "ap-south-1"
gmail_user      = "security-alerts@mycompany.com"
alert_receiver   = "security-team@mycompany.com"

# ============================================
# OPTIONAL - Customize as Needed
# ============================================
environment     = "prod"
key_expiry_days = 90

# Keep these defaults unless you have a reason to change
gmail_password_secret_name = "keyguardian/gmail-password"
kms_key_alias              = "alias/keyguardian"
secrets_prefix             = "keyguardian/ec2/"
table_name                 = "keyguardian-audit-log"
key_naming_pattern         = "^[a-z]+-[a-z]+-[a-z]+-keypair$"
required_tags              = ["Environment", "Team", "Owner"]
cleanup_schedule           = "cron(0 2 * * ? *)"
```

---

## 🔒 AWS Secrets Manager

### Secret 1: Gmail App Password

**Name**: `keyguardian/gmail-password` (or whatever you set in `gmail_password_secret_name`)

**What to Store**: Your Gmail App Password (16 characters, no spaces)

**How to Create**:

1. **Get Gmail App Password** (see [GMAIL_SETUP.md](GMAIL_SETUP.md)):
   - Enable 2-Step Verification on Gmail
   - Generate App Password: Security → 2-Step Verification → App passwords
   - Select "Mail" and "Other (Custom name)" → Name: "KeyGuardian"
   - Copy the 16-character password (remove spaces)

2. **Store in Secrets Manager** (BEFORE running Terraform):

```bash
# Set your region
export AWS_REGION=ap-south-1

# Create the secret
aws secretsmanager create-secret \
  --name keyguardian/gmail-password \
  --description "Gmail app-specific password for KeyGuardian alerts" \
  --secret-string "abcdefghijklmnop" \
  --region $AWS_REGION
```

**Important**: 
- Replace `abcdefghijklmnop` with your actual 16-character App Password
- Remove spaces from the password Google gives you
- The secret name must match `gmail_password_secret_name` in `terraform.tfvars`

### Secret 2: EC2 Private Keys (Auto-Created)

**Name Pattern**: `keyguardian/ec2/<region>/<key-name>`

**What to Store**: EC2 key pair private keys (automatically stored by Lambda)

**How it Works**: 
- Created automatically when new key pairs are detected
- You don't need to create these manually
- Example: `keyguardian/ec2/ap-south-1/prod-devops-john-keypair`

---

## 📋 Configuration Checklist

### Before Running Terraform

- [ ] Created `terraform/terraform.tfvars` from example
- [ ] Set `gmail_user` to your Gmail address
- [ ] Set `alert_receiver` to recipient email
- [ ] Set `aws_region` to your target region
- [ ] Generated Gmail App Password (see [GMAIL_SETUP.md](GMAIL_SETUP.md))
- [ ] Stored Gmail App Password in Secrets Manager
- [ ] Verified secret name matches `gmail_password_secret_name` in tfvars

### Optional Customizations

- [ ] Customized `key_expiry_days` if needed
- [ ] Customized `key_naming_pattern` for your naming convention
- [ ] Customized `cleanup_schedule` for different time
- [ ] Customized `environment` tag

---

## 🔍 Verification

### Verify Terraform Variables

```bash
cd terraform
terraform validate
terraform plan  # Review what will be created
```

### Verify Secrets Manager Secret

```bash
# Check if secret exists
aws secretsmanager describe-secret \
  --secret-id keyguardian/gmail-password \
  --region ap-south-1

# Note: You cannot retrieve the secret value via CLI for security
```

### Verify Configuration After Deployment

```bash
# Check Lambda environment variables
aws lambda get-function-configuration \
  --function-name keyguardian-event-handler \
  --query 'Environment.Variables' \
  --region ap-south-1
```

---

## 🔄 Updating Configuration

### Update Terraform Variables

1. Edit `terraform/terraform.tfvars`
2. Run `terraform plan` to see changes
3. Run `terraform apply` to apply changes

### Update Gmail Password

```bash
# Update the secret value
aws secretsmanager update-secret \
  --secret-id keyguardian/gmail-password \
  --secret-string "new-16-character-password" \
  --region ap-south-1

# No need to redeploy Terraform - Lambda reads from Secrets Manager at runtime
```

---

## 🚨 Common Mistakes

### ❌ Storing Gmail Password in Terraform

**Wrong**:
```hcl
gmail_password = "abcdefghijklmnop"  # DON'T DO THIS!
```

**Correct**: Store in Secrets Manager, reference by name in Terraform

### ❌ Mismatched Secret Names

**Problem**: Secret name in Secrets Manager doesn't match `gmail_password_secret_name` in tfvars

**Solution**: Make sure they match exactly:
- Secrets Manager: `keyguardian/gmail-password`
- tfvars: `gmail_password_secret_name = "keyguardian/gmail-password"`

### ❌ Using Regular Gmail Password

**Wrong**: Using your regular Gmail account password

**Correct**: Must use App Password (16 characters, generated from Google Account settings)

### ❌ Forgetting to Create Secret Before Terraform

**Problem**: Terraform deployment fails because secret doesn't exist

**Solution**: Always create the Gmail password secret in Secrets Manager BEFORE running `terraform apply`

---

## 📊 Configuration Summary

| Item | Location | Sensitive? | Required? |
|------|----------|------------|-----------|
| Gmail address | `terraform.tfvars` (`gmail_user`) | No | Yes |
| Alert receiver | `terraform.tfvars` (`alert_receiver`) | No | Yes |
| AWS region | `terraform.tfvars` (`aws_region`) | No | Yes |
| Gmail App Password | Secrets Manager | **Yes** | Yes |
| Key expiry days | `terraform.tfvars` (`key_expiry_days`) | No | No (default: 90) |
| Naming pattern | `terraform.tfvars` (`key_naming_pattern`) | No | No |
| Cleanup schedule | `terraform.tfvars` (`cleanup_schedule`) | No | No |

---

## 🆘 Need Help?

- See [GMAIL_SETUP.md](GMAIL_SETUP.md) for Gmail App Password setup
- See [DEPLOYMENT.md](DEPLOYMENT.md) for step-by-step deployment
- Check CloudWatch Logs if Lambda functions fail to authenticate

---

**Remember**: Only the Gmail App Password needs to be in Secrets Manager. Everything else goes in `terraform.tfvars`!

