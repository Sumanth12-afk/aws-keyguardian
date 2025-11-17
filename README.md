# KeyGuardian – EC2 Key Pair Lifecycle Management System

A production-grade AWS security automation system that automatically detects, secures, audits, and rotates EC2 key pairs across AWS accounts and regions.

## 🎯 Overview

KeyGuardian provides comprehensive lifecycle management for EC2 key pairs:

- **Real-time Detection**: Automatically detects EC2 key pair creation via CloudTrail and EventBridge
- **Security Validation**: Validates naming conventions and required tags
- **Secure Storage**: Encrypts and stores private keys in AWS Secrets Manager with KMS encryption
- **Audit Logging**: Records all key pair metadata in DynamoDB with TTL
- **Email Alerts**: Sends Gmail notifications for key creation, validation failures, and deletions
- **Automated Cleanup**: Periodically deletes expired or unused key pairs (>90 days)

## 🏗️ Architecture

```
AWS CloudTrail → EventBridge (CreateKeyPair event) → Lambda (Validator & Recorder)
                                                              ↓
                                    AWS Secrets Manager (private key, KMS-encrypted)
                                                              ↓
                                    DynamoDB (audit log with TTL)
                                                              ↓
                                    Gmail SMTP (alert system)
                                                              ↓
                                    Scheduled Lambda (cleanup handler)
```

## 📋 Prerequisites

- AWS Account with appropriate permissions
- Terraform >= 1.0
- Python 3.11 (for local testing)
- AWS CLI configured
- Gmail account with App Password enabled
- CloudTrail enabled in your AWS account

## 🚀 Quick Start

### 1. Clone and Setup

```bash
git clone <repository-url>
cd Key_Guardian
```

### 2. Configure Environment Variables

Copy the example environment file and update with your values:

```bash
cp .env.example .env
```

Edit `.env` with your configuration:

```bash
AWS_REGION=ap-south-1
GMAIL_USER=your_email@gmail.com
GMAIL_PASSWORD=your_app_specific_password
ALERT_RECEIVER=security-team@example.com
KEY_EXPIRY_DAYS=90
```

### 3. Create Gmail App Password

See [GMAIL_SETUP.md](GMAIL_SETUP.md) for detailed step-by-step instructions.

Quick steps:
1. Go to [Google Account Security](https://myaccount.google.com/security)
2. Enable 2-Step Verification
3. Generate an App Password:
   - Go to Security → 2-Step Verification → App passwords
   - Select "Mail" and "Other (Custom name)"
   - Enter "KeyGuardian" as the name
   - Copy the generated 16-character password (remove spaces)

### 4. Store Gmail Password in AWS Secrets Manager

Before deploying, store your Gmail app password:

```bash
aws secretsmanager create-secret \
  --name keyguardian/gmail-password \
  --secret-string "your-app-specific-password" \
  --region ap-south-1
```

### 5. Deploy Infrastructure

Navigate to the Terraform directory:

```bash
cd terraform
```

Initialize Terraform:

```bash
terraform init
```

Create a `terraform.tfvars` file:

```hcl
aws_region              = "ap-south-1"
environment             = "prod"
gmail_user              = "your_email@gmail.com"
alert_receiver          = "security-team@example.com"
key_expiry_days         = 90
cleanup_schedule        = "cron(0 2 * * ? *)"  # Daily at 2 AM UTC
```

Review the plan:

```bash
terraform plan
```

Deploy:

```bash
terraform apply
```

### 6. Verify Deployment

Check that all resources were created:

```bash
terraform output
```

Verify Lambda functions:

```bash
aws lambda list-functions --query "Functions[?contains(FunctionName, 'keyguardian')]"
```

## ⚠️ Important Notes

### Existing Key Pairs (Created Before KeyGuardian)

**Important**: Key pairs created before KeyGuardian was deployed are NOT automatically tracked. They will:
- ❌ NOT appear in DynamoDB audit logs
- ❌ NOT be automatically deleted by cleanup handler
- ❌ NOT have private keys in Secrets Manager

**Solution**: Use the migration script to import existing key pairs:

```bash
# Install dependencies
pip install boto3

# Migrate all existing key pairs
python scripts/migrate_existing_keypairs.py --all-regions

# Or migrate a specific region
python scripts/migrate_existing_keypairs.py --region ap-south-1

# Dry run first to see what would be imported
python scripts/migrate_existing_keypairs.py --all-regions --dry-run
```

See [scripts/README.md](scripts/README.md) for detailed migration instructions.

**Note**: Private keys for existing key pairs cannot be recovered. Only the metadata will be imported.

### CloudTrail and Private Key Material

**Important**: CloudTrail events for `CreateKeyPair` API calls may not include the private key material in the `responseElements` for security reasons. The private key is only available when:

1. The key pair is created via AWS API/CLI (not AWS Console)
2. The response is captured before CloudTrail processes it

If the private key is not available in the CloudTrail event:
- ✅ The system will still log the key pair creation to DynamoDB
- ✅ Validation will still occur
- ✅ Alerts will still be sent
- ⚠️ The private key will not be stored in Secrets Manager

**Workaround**: For key pairs created via AWS Console, you'll need to manually store the private key in Secrets Manager if needed, or ensure key pairs are created via API/CLI.

## 🧪 Testing

### 1. Test Key Pair Creation Detection

Create a test key pair:

```bash
aws ec2 create-key-pair \
  --key-name prod-devops-john-keypair \
  --region ap-south-1
```

**Expected Results:**
- ✅ Lambda function triggered via EventBridge
- ✅ Private key stored in Secrets Manager: `keyguardian/ec2/ap-south-1/prod-devops-john-keypair`
- ✅ Audit log entry created in DynamoDB
- ✅ Gmail alert received

### 2. Verify Secrets Manager

```bash
aws secretsmanager list-secrets \
  --filters Key=name,Values=keyguardian/ec2/ \
  --region ap-south-1
```

### 3. Check DynamoDB Audit Log

```bash
aws dynamodb scan \
  --table-name keyguardian-audit-log \
  --region ap-south-1
```

### 4. Test Cleanup Handler

Manually trigger the cleanup Lambda:

```bash
aws lambda invoke \
  --function-name keyguardian-cleanup-handler \
  --payload '{}' \
  --region ap-south-1 \
  response.json

cat response.json
```

### 5. Test Invalid Key Pair (Validation Failure)

Create a key pair with invalid naming:

```bash
aws ec2 create-key-pair \
  --key-name invalid-key-name \
  --region ap-south-1
```

**Expected Results:**
- ⚠️ Validation fails
- ⚠️ Status set to `VALIDATION_FAILED` in DynamoDB
- ⚠️ Alert email sent with validation errors

## 🛠️ Operational Commands

### View All Managed Keys

List all key pairs tracked by KeyGuardian:

```bash
aws dynamodb scan \
  --table-name keyguardian-audit-log \
  --region ap-south-1 \
  --query 'Items[*].[KeyName.S, Region.S, ValidationStatus.S, Status.S]' \
  --output table
```

### Check Lambda Logs

Monitor event handler in real-time:

```bash
aws logs tail /aws/lambda/keyguardian-event-handler --follow --region ap-south-1
```

Check cleanup handler logs:

```bash
aws logs tail /aws/lambda/keyguardian-cleanup-handler --follow --region ap-south-1
```

View recent events:

```bash
aws logs tail /aws/lambda/keyguardian-event-handler --since 5m --region ap-south-1
```

### List All Stored Private Keys

View all private keys stored in Secrets Manager:

```bash
aws secretsmanager list-secrets \
  --region ap-south-1 \
  --query 'SecretList[?starts_with(Name, `keyguardian/ec2/`)].[Name, CreatedDate]' \
  --output table
```

### Retrieve a Private Key

Get a specific private key from Secrets Manager:

```bash
aws secretsmanager get-secret-value \
  --secret-id keyguardian/ec2/ap-south-1/prod-devops-demo-keypair \
  --region ap-south-1 \
  --query SecretString \
  --output text
```

### Check Specific Key Pair Details

Get details for a specific key pair:

```bash
aws dynamodb get-item \
  --table-name keyguardian-audit-log \
  --key '{"KeyName": {"S": "prod-devops-demo-keypair"}, "Region": {"S": "ap-south-1"}}' \
  --region ap-south-1
```

### Delete Test Keys

Clean up test key pairs:

```bash
# Delete from EC2
aws ec2 delete-key-pair --key-name test-keyguardian-152808 --region ap-south-1
aws ec2 delete-key-pair --key-name test-email-notification --region ap-south-1
aws ec2 delete-key-pair --key-name prod-devops-demo-keypair --region ap-south-1

# Delete from Secrets Manager (if needed)
aws secretsmanager delete-secret \
  --secret-id keyguardian/ec2/ap-south-1/test-email-notification \
  --region ap-south-1 \
  --force-delete-without-recovery
```

### Check Lambda Function Status

Verify Lambda functions are active:

```bash
aws lambda list-functions \
  --query "Functions[?contains(FunctionName, 'keyguardian')].[FunctionName, Runtime, LastModified]" \
  --output table \
  --region ap-south-1
```

### Check EventBridge Rules

List all KeyGuardian EventBridge rules:

```bash
aws events list-rules \
  --region ap-south-1 \
  --query "Rules[?contains(Name, 'keyguardian')].[Name,State,ScheduleExpression]" \
  --output table
```

### Check CloudTrail Status

Verify CloudTrail is logging:

```bash
aws cloudtrail get-trail-status \
  --name keyguardian-trail \
  --region ap-south-1
```

### Manually Trigger Cleanup

Run the cleanup handler manually:

```bash
aws lambda invoke \
  --function-name keyguardian-cleanup-handler \
  --region ap-south-1 \
  --log-type Tail \
  response.json && cat response.json
```

### View DynamoDB Table Info

Check table status and item count:

```bash
aws dynamodb describe-table \
  --table-name keyguardian-audit-log \
  --region ap-south-1 \
  --query "Table.[TableName,TableStatus,ItemCount]" \
  --output table
```

### Update Gmail Password

Update the Gmail App Password in Secrets Manager:

```bash
aws secretsmanager update-secret \
  --secret-id keyguardian/gmail-password \
  --secret-string "your-new-app-password" \
  --region ap-south-1
```

### Check KMS Key Status

Verify KMS key is enabled:

```bash
aws kms describe-key \
  --key-id alias/keyguardian \
  --region ap-south-1 \
  --query 'KeyMetadata.[KeyId,Enabled,KeyState]' \
  --output table
```

## 📁 Project Structure

```
keyguardian/
├── terraform/
│   ├── main.tf              # Terraform configuration
│   ├── variables.tf         # Variable definitions
│   ├── outputs.tf           # Output values
│   ├── lambda.tf            # Lambda functions and IAM roles
│   ├── dynamodb.tf          # DynamoDB table
│   ├── eventbridge.tf       # EventBridge rules
│   ├── secretsmanager.tf    # Secrets Manager resources
│   └── kms.tf               # KMS key for encryption
│
├── lambda/
│   ├── key_event_handler.py    # Handles CreateKeyPair events
│   ├── key_cleanup_handler.py  # Scheduled cleanup job
│   ├── gmail_notifier.py       # Gmail SMTP alerts
│   ├── dynamo_logger.py        # DynamoDB audit logging
│   ├── secrets_writer.py       # Secrets Manager operations
│   ├── utils.py                # Helper functions
│   └── requirements.txt        # Python dependencies
│
├── .env.example            # Environment variables template
├── README.md               # This file
└── SECURITY.md             # Security best practices
```

## ⚙️ Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `AWS_REGION` | AWS region for resources | `ap-south-1` |
| `GMAIL_USER` | Gmail address for sending alerts | Required |
| `GMAIL_PASSWORD_SECRET` | Secrets Manager secret name for Gmail password | `keyguardian/gmail-password` |
| `ALERT_RECEIVER` | Email address to receive alerts | Required |
| `KEY_EXPIRY_DAYS` | Days before key pairs expire | `90` |
| `KMS_KEY_ALIAS` | KMS key alias | `alias/keyguardian` |
| `TABLE_NAME` | DynamoDB table name | `keyguardian-audit-log` |
| `SECRETS_PREFIX` | Prefix for Secrets Manager secrets | `keyguardian/ec2/` |
| `KEY_NAMING_PATTERN` | Regex pattern for key naming | `^[a-z]+-[a-z]+-[a-z]+-keypair$` |
| `REQUIRED_TAGS` | Comma-separated required tags | `Environment,Team,Owner` |

### Key Naming Convention

Key pairs must follow the pattern: `<env>-<team>-<user>-keypair`

Examples:
- ✅ `prod-devops-john-keypair`
- ✅ `dev-backend-alice-keypair`
- ❌ `my-key` (invalid)
- ❌ `PROD-DEVOPS-JOHN-KEYPAIR` (invalid - must be lowercase)

### Cleanup Schedule

The cleanup handler runs on a schedule defined by `cleanup_schedule` (default: daily at 2 AM UTC).

To change the schedule, update the EventBridge cron expression in `terraform.tfvars`:

```hcl
cleanup_schedule = "cron(0 3 * * ? *)"  # Daily at 3 AM UTC
```

## 🔒 Security Features

- **KMS Encryption**: All Secrets Manager secrets encrypted with customer-managed KMS key
- **Least Privilege IAM**: Lambda functions have minimal required permissions
- **No CloudWatch Logging of Keys**: Private keys are never logged to CloudWatch
- **DynamoDB Encryption**: Audit logs encrypted at rest with KMS
- **TTL-based Cleanup**: Automatic deletion of old audit log entries
- **Secure Gmail Password**: Stored in Secrets Manager, not in environment variables

## 📊 Monitoring

### CloudWatch Logs

View Lambda function logs:

```bash
# Event Handler logs
aws logs tail /aws/lambda/keyguardian-event-handler --follow

# Cleanup Handler logs
aws logs tail /aws/lambda/keyguardian-cleanup-handler --follow
```

### CloudWatch Metrics

Monitor Lambda invocations, errors, and duration in the AWS Console.

### DynamoDB Metrics

Monitor table read/write capacity and throttling in CloudWatch.

## 🛠️ Troubleshooting

### Lambda Function Not Triggered

1. Verify EventBridge rule exists:
   ```bash
   aws events describe-rule --name keyguardian-key-pair-created
   ```

2. Check CloudTrail is enabled and logging EC2 API calls

3. Verify Lambda permissions:
   ```bash
   aws lambda get-policy --function-name keyguardian-event-handler
   ```

### Gmail Alerts Not Sending

1. Verify Gmail password is stored in Secrets Manager:
   ```bash
   aws secretsmanager get-secret-value --secret-id keyguardian/gmail-password
   ```

2. Check Lambda logs for SMTP errors

3. Verify Gmail App Password is correct and 2FA is enabled

### Secrets Manager Access Denied

1. Verify KMS key permissions allow Lambda service

2. Check IAM role has `secretsmanager:GetSecretValue` permission

### DynamoDB Write Failures

1. Check table exists and is in correct region

2. Verify IAM role has DynamoDB write permissions

3. Check for throttling in CloudWatch metrics

## 🔄 Updating

### Update Lambda Code

1. Make changes to Lambda functions in `lambda/` directory

2. Re-deploy Terraform:
   ```bash
   cd terraform
   terraform apply
   ```

Terraform will automatically package and update the Lambda functions.

### Update Configuration

1. Modify `terraform.tfvars`

2. Apply changes:
   ```bash
   terraform apply
   ```

## 🗑️ Cleanup

To destroy all resources:

```bash
cd terraform
terraform destroy
```

**Warning**: This will delete:
- All Lambda functions
- DynamoDB table and data
- Secrets Manager secrets
- KMS key (after 30-day deletion window)
- EventBridge rules

## 🚧 Challenges & Solutions

During the development and deployment of KeyGuardian, we encountered and resolved several challenges:

### 1. CloudTrail Not Sending Events to EventBridge

**Challenge:** Lambda functions were not being triggered despite EventBridge rules being configured correctly.

**Root Cause:** CloudTrail was not initially included in the infrastructure, so `CreateKeyPair` events were not being captured.

**Solution:** Added CloudTrail configuration to Terraform with multi-region support:
```hcl
resource "aws_cloudtrail" "keyguardian" {
  is_multi_region_trail = true
  include_global_service_events = true
}
```

**Learning:** Always verify that the event source (CloudTrail) is properly configured before debugging event-driven architectures.

---

### 2. Reserved Lambda Environment Variables

**Challenge:** Terraform deployment failed with error:
```
InvalidParameterValueException: Lambda was unable to configure your environment 
variables because the environment variables you have provided contains reserved 
keys that are currently not supported for modification. Reserved keys used in 
this request: AWS_REGION
```

**Root Cause:** `AWS_REGION` is a reserved Lambda environment variable that cannot be set manually.

**Solution:** Removed `AWS_REGION` from Lambda environment variables and updated `utils.py` to retrieve the region dynamically:
```python
AWS_REGION = os.environ.get('AWS_DEFAULT_REGION', boto3.Session().region_name or 'ap-south-1')
```

**Learning:** Always check AWS documentation for reserved environment variables before configuring Lambda functions.

---

### 3. DynamoDB KMS Encryption Attribute Error

**Challenge:** Terraform plan failed with:
```
Error: Unsupported argument
An argument named "kms_key_id" is not expected here.
```

**Root Cause:** The DynamoDB table encryption configuration was using an outdated attribute name.

**Solution:** Changed `kms_key_id` to `kms_key_arn` in the `server_side_encryption` block:
```hcl
server_side_encryption {
  enabled     = true
  kms_key_arn = aws_kms_key.keyguardian.arn
}
```

**Learning:** AWS provider syntax can change between versions; always refer to the latest documentation.

---

### 4. Secrets Manager Secret Name Format Validation

**Challenge:** Terraform failed when trying to create a secret with the full ARN instead of the simple name:
```
Error: only alphanumeric characters and /_+=.@- special characters are allowed in "name"
```

**Root Cause:** The `terraform.tfvars` file incorrectly contained the full secret ARN instead of just the name.

**Solution:** Used the simple secret name format:
```hcl
gmail_password_secret_name = "keyguardian/gmail-password"  # Not the ARN!
```

**Learning:** Secrets Manager resources require simple names, not ARNs, for the `name` parameter.

---

### 5. Gmail SMTP Authentication Failure

**Challenge:** Email notifications failed with:
```
Failed to send Gmail alert: (535, b'5.7.8 Username and Password not accepted.')
```

**Root Cause:** Using regular Gmail password instead of an App Password, or 2FA not enabled.

**Solution:** 
1. Enabled 2-Step Verification on Gmail account
2. Generated a 16-character App Password
3. Stored the App Password in Secrets Manager

**Learning:** Gmail requires App Passwords for third-party applications when 2FA is enabled.

---

### 6. Migration Script Region Mismatch

**Challenge:** Migration script failed with:
```
ResourceNotFoundException: Requested resource not found
```

**Root Cause:** The script was using the default AWS region instead of the region where KeyGuardian was deployed (`ap-south-1`).

**Solution:** Hardcoded the KeyGuardian deployment region for DynamoDB and Secrets Manager clients:
```python
dynamodb = boto3.resource('dynamodb', region_name='ap-south-1')
secrets_client = boto3.client('secretsmanager', region_name='ap-south-1')
```

**Learning:** When working with multi-region resources, explicitly specify the region for centralized services.

---

### 7. S3 Bucket Deletion with Versioning Enabled

**Challenge:** Terraform destroy failed:
```
Error: deleting S3 Bucket: BucketNotEmpty: The bucket you tried to delete is not empty. 
You must delete all versions in the bucket.
```

**Root Cause:** S3 buckets with versioning enabled retain object versions that must be deleted separately.

**Solution:** Created a PowerShell script to delete all versions and delete markers:
```powershell
$versions = aws s3api list-object-versions --bucket <bucket-name> | ConvertFrom-Json
foreach ($version in $versions.Versions) {
    aws s3api delete-object --bucket <bucket-name> --key $version.Key --version-id $version.VersionId
}
```

**Learning:** Always account for S3 versioning when planning infrastructure teardown; consider using `force_destroy = true` for non-production environments.

---

### 8. Terraform Backend State Lock Table Not Found

**Challenge:** Terraform destroy failed with:
```
Error acquiring the state lock: ResourceNotFoundException: 
Requested resource not found (DynamoDB table "terraform-state-locks")
```

**Root Cause:** The DynamoDB lock table was deleted before the main infrastructure.

**Solution:** Used the `-lock=false` flag to bypass state locking during destruction:
```bash
terraform destroy -lock=false
```

**Learning:** When tearing down infrastructure, destroy backend resources last, or use `-lock=false` if the lock table is already gone.

---

### 9. Multi-Region CloudTrail Configuration

**Challenge:** Key pairs created in regions other than `ap-south-1` were not being detected.

**Root Cause:** CloudTrail was initially configured as a single-region trail.

**Solution:** Enabled multi-region trail:
```hcl
is_multi_region_trail = true
```

**Learning:** Always enable multi-region trails when building solutions that need to monitor resources across all AWS regions.

---

### 10. Invalid Key Pair Names in Migration

**Challenge:** Migration script encountered key pairs with invalid names like `,,,,`.

**Root Cause:** Some legacy key pairs had non-standard naming that violated Secrets Manager naming constraints.

**Solution:** Added validation to skip invalid key names:
```python
if not key_name or not key_name.strip() or key_name.strip() == ',':
    print(f"⚠️  Skipping invalid key name: '{key_name}'")
    continue
```

**Learning:** Always validate input data and implement graceful error handling for legacy resources.

---

## 📝 License

This project is provided as-is for educational and production use.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## 📧 Support

For issues and questions, please open an issue in the repository.

---

**KeyGuardian** - Automated EC2 Key Pair Lifecycle Management for AWS

