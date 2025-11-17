# KeyGuardian Deployment Guide

This guide provides step-by-step instructions for deploying KeyGuardian to your AWS account.

## Prerequisites Checklist

- [ ] AWS Account with admin/appropriate permissions
- [ ] AWS CLI installed and configured (`aws configure`)
- [ ] Terraform >= 1.0 installed
- [ ] CloudTrail enabled in your AWS account
- [ ] Gmail account with 2FA enabled
- [ ] Gmail App Password generated

## Step 1: Prepare Gmail App Password

**📖 For detailed instructions, see [GMAIL_SETUP.md](GMAIL_SETUP.md)**

Quick steps:
1. Go to [Google Account Security](https://myaccount.google.com/security)
2. Enable **2-Step Verification** if not already enabled
3. Go to **App passwords** (under 2-Step Verification)
4. Select:
   - App: **Mail**
   - Device: **Other (Custom name)**
   - Name: **KeyGuardian**
5. Click **Generate**
6. **Copy the 16-character password** (remove spaces - you'll need this in Step 3)

## Step 2: Clone and Configure

```bash
# Clone the repository
git clone <repository-url>
cd Key_Guardian

# Copy example files
cp terraform/terraform.tfvars.example terraform/terraform.tfvars
cp .env.example .env  # If .env.example exists
```

## Step 3: Store Gmail Password in Secrets Manager

**Before deploying Terraform**, create the Gmail password secret:

```bash
# Set your region
export AWS_REGION=ap-south-1

# Create the secret (replace with your actual app password)
aws secretsmanager create-secret \
  --name keyguardian/gmail-password \
  --description "Gmail app-specific password for KeyGuardian alerts" \
  --secret-string "your-16-character-app-password" \
  --region $AWS_REGION
```

**Note**: If the secret already exists, you can update it:
```bash
aws secretsmanager update-secret \
  --secret-id keyguardian/gmail-password \
  --secret-string "your-16-character-app-password" \
  --region $AWS_REGION
```

## Step 4: Configure Terraform Variables

Edit `terraform/terraform.tfvars`:

```hcl
# AWS Configuration
aws_region = "ap-south-1"
environment = "prod"

# Gmail Configuration
gmail_user              = "your-email@gmail.com"
alert_receiver          = "security-team@example.com"

# Key Configuration
key_expiry_days = 90

# Other settings can use defaults or customize as needed
```

## Step 5: Initialize Terraform

```bash
cd terraform
terraform init
```

If you're using an S3 backend for state, uncomment and configure the backend in `versions.tf`:

```hcl
backend "s3" {
  bucket = "your-terraform-state-bucket"
  key    = "keyguardian/terraform.tfstate"
  region = "ap-south-1"
  encrypt = true
}
```

Then run `terraform init` again.

## Step 6: Review Terraform Plan

```bash
terraform plan
```

Review the output carefully. You should see:
- Lambda functions (2)
- DynamoDB table (1)
- KMS key (1)
- Secrets Manager secret reference (1)
- EventBridge rules (2)
- IAM roles and policies (2)

## Step 7: Deploy Infrastructure

```bash
terraform apply
```

Type `yes` when prompted. The deployment typically takes 2-5 minutes.

## Step 8: Verify Deployment

### Check Terraform Outputs

```bash
terraform output
```

### Verify Lambda Functions

```bash
aws lambda list-functions \
  --query "Functions[?contains(FunctionName, 'keyguardian')].[FunctionName, Runtime, LastModified]" \
  --output table
```

### Verify DynamoDB Table

```bash
aws dynamodb describe-table \
  --table-name keyguardian-audit-log \
  --region ap-south-1
```

### Verify EventBridge Rules

```bash
aws events list-rules \
  --name-prefix keyguardian \
  --region ap-south-1
```

### Verify KMS Key

```bash
aws kms describe-key \
  --key-id alias/keyguardian \
  --region ap-south-1
```

## Step 9: Test the System

### Test 1: Create a Valid Key Pair

```bash
aws ec2 create-key-pair \
  --key-name prod-devops-john-keypair \
  --region ap-south-1
```

**Expected Results:**
1. Check CloudWatch Logs for the event handler:
   ```bash
   aws logs tail /aws/lambda/keyguardian-event-handler --follow
   ```

2. Verify secret was created:
   ```bash
   aws secretsmanager list-secrets \
     --filters Key=name,Values=keyguardian/ec2/ \
     --region ap-south-1
   ```

3. Check DynamoDB:
   ```bash
   aws dynamodb get-item \
     --table-name keyguardian-audit-log \
     --key '{"KeyName": {"S": "prod-devops-john-keypair"}, "Region": {"S": "ap-south-1"}}' \
     --region ap-south-1
   ```

4. Check your email for the alert

### Test 2: Create an Invalid Key Pair

```bash
aws ec2 create-key-pair \
  --key-name invalid-key \
  --region ap-south-1
```

**Expected Results:**
- Validation should fail
- Status in DynamoDB should be `VALIDATION_FAILED`
- Alert email should indicate validation failure

### Test 3: Manual Cleanup Trigger

```bash
aws lambda invoke \
  --function-name keyguardian-cleanup-handler \
  --payload '{}' \
  --region ap-south-1 \
  response.json

cat response.json
```

## Step 10: Migrate Existing Key Pairs (If Applicable)

If you have existing EC2 key pairs created before KeyGuardian deployment, import them:

```bash
# Install Python dependencies
pip install boto3

# Run migration script (dry run first)
python scripts/migrate_existing_keypairs.py --all-regions --dry-run

# Review the output, then run for real
python scripts/migrate_existing_keypairs.py --all-regions
```

**Important Notes:**
- Existing key pairs won't have private keys in Secrets Manager
- Keys estimated to be >90 days old will be marked as EXPIRED
- Review imported keys before cleanup runs to avoid deleting important keys

See [scripts/README.md](scripts/README.md) for more details.

## Step 11: Configure CloudWatch Alarms (Optional but Recommended)

Create alarms for:
- Lambda function errors
- Lambda function throttles
- DynamoDB throttling
- Secrets Manager API failures

Example:

```bash
aws cloudwatch put-metric-alarm \
  --alarm-name keyguardian-event-handler-errors \
  --alarm-description "Alert when event handler has errors" \
  --metric-name Errors \
  --namespace AWS/Lambda \
  --statistic Sum \
  --period 300 \
  --threshold 1 \
  --comparison-operator GreaterThanThreshold \
  --evaluation-periods 1 \
  --dimensions Name=FunctionName,Value=keyguardian-event-handler \
  --alarm-actions arn:aws:sns:ap-south-1:ACCOUNT_ID:alerts-topic
```

## Troubleshooting

### Lambda Function Not Triggered

1. **Check EventBridge Rule:**
   ```bash
   aws events describe-rule --name keyguardian-key-pair-created
   ```

2. **Verify CloudTrail is enabled:**
   ```bash
   aws cloudtrail describe-trails
   ```

3. **Check Lambda permissions:**
   ```bash
   aws lambda get-policy --function-name keyguardian-event-handler
   ```

### Gmail Alerts Not Working

1. **Verify secret exists:**
   ```bash
   aws secretsmanager get-secret-value --secret-id keyguardian/gmail-password
   ```

2. **Check Lambda logs for SMTP errors:**
   ```bash
   aws logs tail /aws/lambda/keyguardian-event-handler --follow
   ```

3. **Test Gmail credentials manually:**
   ```python
   import smtplib
   server = smtplib.SMTP('smtp.gmail.com', 587)
   server.starttls()
   server.login('your-email@gmail.com', 'your-app-password')
   ```

### Secrets Manager Access Denied

1. **Check KMS key policy:**
   ```bash
   aws kms get-key-policy --key-id alias/keyguardian --policy-name default
   ```

2. **Verify IAM role permissions:**
   ```bash
   aws iam get-role-policy \
     --role-name keyguardian-event-handler-role \
     --policy-name keyguardian-event-handler-policy
   ```

## Post-Deployment Checklist

- [ ] All Terraform resources created successfully
- [ ] Lambda functions deployed and have correct environment variables
- [ ] EventBridge rules active and targeting Lambda functions
- [ ] DynamoDB table created with encryption enabled
- [ ] KMS key created and accessible
- [ ] Gmail password stored in Secrets Manager
- [ ] Test key pair creation works
- [ ] Alerts received via email
- [ ] CloudWatch Logs accessible
- [ ] Cleanup handler can be manually triggered

## Next Steps

1. **Monitor CloudWatch Logs** for the first few days
2. **Review DynamoDB audit logs** regularly
3. **Set up CloudWatch Alarms** for critical metrics
4. **Document your specific naming conventions** for your team
5. **Schedule regular reviews** of expired keys before cleanup

## Rollback

If you need to rollback:

```bash
cd terraform
terraform destroy
```

**Warning**: This will delete all resources including:
- All stored private keys in Secrets Manager
- All audit logs in DynamoDB
- The KMS key (after 30-day deletion window)

Make sure to backup any important data before destroying.

---

For more information, see [README.md](README.md) and [SECURITY.md](SECURITY.md).

