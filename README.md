# KeyGuardian – EC2 Key Pair Lifecycle Management System

![AWS](https://img.shields.io/badge/AWS-100000?style=flat&logo=amazon&logoColor=FFFFFF&labelColor=5C5C5C&color=FF9900)
![Terraform](https://img.shields.io/badge/Terraform-100000?style=flat&logo=terraform&logoColor=white&labelColor=5C5C5C&color=7B42BC)
![Python](https://img.shields.io/badge/Python_3.11-100000?style=flat&logo=python&logoColor=white&labelColor=5C5C5C&color=3776AB)
![License](https://img.shields.io/badge/License-MIT-green.svg)

## Overview

**KeyGuardian** is a production-grade AWS security automation system that provides comprehensive lifecycle management for EC2 key pairs. It automatically detects, secures, audits, and rotates EC2 key pairs across AWS accounts and regions using event-driven architecture.

The solution eliminates manual key management overhead while ensuring compliance with security best practices and regulatory requirements through automated governance, encrypted storage, and audit logging.

---

## Problem Statement

Organizations face significant security challenges with EC2 key pair management:

### 🔴 **Security Risks**
- **Untracked Key Pairs**: Keys created manually often lack centralized tracking
- **Private Key Exposure**: Private keys downloaded to local machines without backup
- **No Encryption at Rest**: Keys stored insecurely on developer workstations
- **Orphaned Keys**: Unused keys remain active indefinitely, increasing attack surface

### 📋 **Compliance Challenges**
- **Lack of Audit Trail**: No visibility into who created which keys and when
- **No Lifecycle Policy**: Keys never expire or rotate automatically
- **Failed Audits**: Missing documentation for SOC2, ISO 27001, PCI-DSS requirements
- **No Naming Standards**: Inconsistent key naming prevents policy enforcement

### 💰 **Operational Overhead**
- **Manual Cleanup**: IT teams spend hours identifying and removing old keys
- **Security Incidents**: Lost or compromised keys require emergency response
- **No Notifications**: Key creation events go unnoticed until security reviews

**Result:** Increased breach risk, compliance failures, and wasted engineering time.

---

## Solution

KeyGuardian provides **fully automated, event-driven governance** for EC2 key pair lifecycle management:

### 🛡️ **Automated Security Workflow**

```
EC2 Key Pair Creation
         ↓
   CloudTrail Event
         ↓
   EventBridge Rule
         ↓
   Lambda Validator
         ↓
   ├─→ Secrets Manager (Private Key Encrypted with KMS)
   ├─→ DynamoDB (Audit Log with TTL)
   └─→ Gmail SMTP Alert (Admin Notification)
         ↓
   Scheduled Cleanup Lambda (Every 12 Hours)
         ↓
   Auto-Delete Expired Keys (>90 Days)
```

### ✅ **Key Capabilities**

| Feature | Benefit |
|---------|---------|
| **Real-Time Detection** | CloudTrail captures every `CreateKeyPair` API call across all regions |
| **Secure Storage** | Private keys encrypted with AWS KMS and stored in Secrets Manager |
| **Audit Logging** | Complete metadata tracked in DynamoDB with automatic TTL cleanup |
| **Policy Enforcement** | Validates naming conventions and required tags before storage |
| **Email Alerts** | Instant Gmail notifications for all key creation events |
| **Automated Cleanup** | Scheduled Lambda deletes keys older than 90 days |
| **Multi-Region Support** | Monitors and manages keys across all 17 AWS regions |
| **Compliance Ready** | Aligns with CIS Benchmarks, SOC2, NIST 800-53, PCI-DSS |

---

## AWS Services Used

KeyGuardian leverages native AWS services for a serverless, scalable architecture:

| Service | Purpose |
|---------|---------|
| **AWS CloudTrail** | Captures all EC2 API events in real-time across regions |
| **Amazon EventBridge** | Routes `CreateKeyPair` events to Lambda for processing |
| **AWS Lambda** | Executes validation, storage, and cleanup logic (Python 3.11) |
| **AWS Secrets Manager** | Stores private keys with AES-256 encryption via KMS |
| **AWS Key Management Service (KMS)** | Manages encryption keys for Secrets Manager and DynamoDB |
| **Amazon DynamoDB** | Stores audit logs with automatic TTL-based expiration |
| **Amazon EC2** | Source of key pair creation events |
| **Gmail SMTP / Amazon SES** | Sends real-time alerts to security teams |
| **AWS IAM** | Enforces least-privilege access for Lambda execution roles |
| **Amazon S3** | Stores CloudTrail logs and Terraform state (optional) |

**Cost Estimate:** <$2/month on AWS Free Tier for typical usage (5-10 keys/month).

---

## Architecture

### High-Level Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                       AWS Multi-Region                          │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │  User Creates EC2 Key Pair (Console/CLI/API)             │  │
│  └────────────────────────────┬──────────────────────────────┘  │
│                               ↓                                 │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │             AWS CloudTrail (Multi-Region)                  │ │
│  │  Captures CreateKeyPair API Call + Private Key Material   │ │
│  └────────────────────────────┬──────────────────────────────┘ │
│                               ↓                                 │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │          Amazon EventBridge Rule (Event Filter)            │ │
│  │  Matches: eventName = "CreateKeyPair"                      │ │
│  └────────────────────────────┬──────────────────────────────┘ │
│                               ↓                                 │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │       Lambda: Key Event Handler (Python 3.11)              │ │
│  │  ┌─────────────────────────────────────────────────────┐  │ │
│  │  │ 1. Extract key name, region, user, timestamp        │  │ │
│  │  │ 2. Validate naming pattern (regex)                  │  │ │
│  │  │ 3. Check required tags                              │  │ │
│  │  │ 4. Store private key → Secrets Manager (KMS)        │  │ │
│  │  │ 5. Log metadata → DynamoDB (with TTL)               │  │ │
│  │  │ 6. Send alert → Gmail SMTP                          │  │ │
│  │  └─────────────────────────────────────────────────────┘  │ │
│  └──────┬──────────────┬──────────────┬──────────────────────┘ │
│         ↓              ↓              ↓                         │
│  ┌──────────┐  ┌──────────────┐  ┌──────────────────────────┐ │
│  │  Secrets │  │   DynamoDB   │  │    Gmail SMTP Alert      │ │
│  │  Manager │  │  Audit Log   │  │  (Security Team)         │ │
│  │  + KMS   │  │  (TTL: 90d)  │  └──────────────────────────┘ │
│  └──────────┘  └──────────────┘                                │
│                                                                 │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │    EventBridge Scheduled Rule (cron: 0 */12 * * ? *)      │ │
│  └────────────────────────────┬──────────────────────────────┘ │
│                               ↓                                 │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │       Lambda: Key Cleanup Handler (Python 3.11)            │ │
│  │  ┌─────────────────────────────────────────────────────┐  │ │
│  │  │ 1. Scan DynamoDB for keys > 90 days old             │  │ │
│  │  │ 2. Send deletion warning email                      │  │ │
│  │  │ 3. Delete key pair from EC2                         │  │ │
│  │  │ 4. Delete secret from Secrets Manager               │  │ │
│  │  │ 5. Update DynamoDB status to DELETED                │  │ │
│  │  └─────────────────────────────────────────────────────┘  │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

**Data Flow:**
1. Developer creates EC2 key pair via Console/CLI → CloudTrail logs event
2. EventBridge detects `CreateKeyPair` event → Triggers Lambda
3. Lambda validates naming + tags → Stores private key in Secrets Manager (KMS encrypted)
4. Lambda writes audit log to DynamoDB → Sends Gmail alert
5. Every 12 hours, cleanup Lambda scans for expired keys → Auto-deletes

---

## Key Features

### 🔐 **Security & Compliance**
- ✅ **AES-256 Encryption**: All private keys encrypted at rest using AWS KMS
- ✅ **Zero Trust Model**: Lambda roles follow least-privilege IAM policies
- ✅ **Audit Trail**: Complete metadata logged to DynamoDB with timestamps
- ✅ **No Logging of Keys**: Private keys never written to CloudWatch Logs
- ✅ **Compliance Alignment**: Meets CIS AWS Foundations, SOC2, NIST 800-53, PCI-DSS

### 🚀 **Automation & Efficiency**
- ✅ **Real-Time Detection**: CloudTrail + EventBridge process events in <10 seconds
- ✅ **Multi-Region Support**: Monitors all 17 AWS regions from single deployment
- ✅ **Scheduled Cleanup**: Automatic deletion of keys >90 days old (configurable)
- ✅ **Email Notifications**: Instant alerts via Gmail SMTP for all key events
- ✅ **Terraform IaC**: Entire infrastructure deployed in <5 minutes

### 🛡️ **Policy Enforcement**
- ✅ **Naming Validation**: Regex pattern enforcement (e.g., `prod-team-user-keypair`)
- ✅ **Tag Requirements**: Validates required tags (Environment, Team, Owner)
- ✅ **Validation Failures**: Keys failing validation marked for review
- ✅ **Centralized Config**: All policies defined in Terraform variables

### 📊 **Visibility & Reporting**
- ✅ **DynamoDB Audit Log**: Tracks key name, region, creator, timestamps, status
- ✅ **TTL-Based Cleanup**: Audit logs auto-purge after expiration
- ✅ **CloudWatch Logs**: Lambda execution logs for troubleshooting
- ✅ **Email Summaries**: Daily/weekly reports of key inventory (optional)

---

## Deployment

### Prerequisites

Before deploying KeyGuardian, ensure you have:

- **AWS Account** with administrative access
- **Terraform** v1.3+ installed ([Download](https://www.terraform.io/downloads))
- **AWS CLI** configured with credentials ([Setup Guide](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-quickstart.html))
- **Python 3.11+** for local testing (optional)
- **Gmail App Password** for SMTP alerts ([Setup Guide](./GMAIL_SETUP.md))

**Estimated Deployment Time:** 5-10 minutes

---

### Setup

#### Step 1: Clone Repository

```bash
git clone https://github.com/Sumanth12-afk/aws-keyguardian.git
cd aws-keyguardian
```

#### Step 2: Configure Variables

Copy the example configuration:

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars`:

```hcl
aws_region              = "ap-south-1"
environment             = "prod"
gmail_user              = "security-team@yourcompany.com"
alert_receiver          = "security-team@yourcompany.com"
key_expiry_days         = 90
key_naming_pattern      = "^[a-z]+-[a-z]+-[a-z]+-keypair$"
required_tags           = ["Environment", "Team", "Owner"]
cleanup_schedule        = "cron(0 */12 * * ? *)"  # Every 12 hours
```

#### Step 3: Store Gmail Password in Secrets Manager

```bash
aws secretsmanager create-secret \
  --name keyguardian/gmail-password \
  --secret-string "your-gmail-app-password" \
  --region ap-south-1
```

> **Note:** Generate Gmail App Password at https://myaccount.google.com/apppasswords

#### Step 4: Deploy Infrastructure

```bash
terraform init
terraform plan
terraform apply -auto-approve
```

**Expected Output:**
```
Apply complete! Resources: 23 added, 0 changed, 0 destroyed.

Outputs:
dynamodb_table_name = "keyguardian-audit-log"
event_handler_arn = "arn:aws:lambda:ap-south-1:123456789012:function:keyguardian-event-handler"
kms_key_id = "arn:aws:kms:ap-south-1:123456789012:key/abcd1234-..."
secrets_manager_prefix = "keyguardian/ec2/"
```

#### Step 5: (Optional) Setup S3 Backend for Remote State

```bash
cd terraform/backend-setup
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your bucket name
terraform init
terraform apply -auto-approve

# Return to main terraform directory
cd ..
# Uncomment backend "s3" block in versions.tf
terraform init -migrate-state
```

---

### Validation Steps

#### 1. Test Key Creation Detection

Create a test key pair:

```bash
aws ec2 create-key-pair \
  --key-name prod-devops-john-keypair \
  --region ap-south-1 \
  --query 'KeyMaterial' \
  --output text > test-key.pem
```

**Expected Results:**
- ✅ Lambda function triggered within 10 seconds
- ✅ Private key stored in Secrets Manager: `keyguardian/ec2/ap-south-1/prod-devops-john-keypair`
- ✅ Audit log entry created in DynamoDB
- ✅ Gmail alert received at configured email address

#### 2. Verify Secrets Manager Storage

```bash
aws secretsmanager list-secrets \
  --region ap-south-1 \
  --query 'SecretList[?starts_with(Name, `keyguardian/ec2/`)].[Name, CreatedDate]' \
  --output table
```

**Expected Output:**
```
------------------------------------------------------------------
|                        ListSecrets                             |
+---------------------------------------+------------------------+
|  keyguardian/ec2/ap-south-1/prod-... | 2025-11-17T10:15:30Z  |
+---------------------------------------+------------------------+
```

#### 3. Check DynamoDB Audit Log

```bash
aws dynamodb scan \
  --table-name keyguardian-audit-log \
  --region ap-south-1 \
  --query 'Items[*].[KeyName.S, Region.S, ValidationStatus.S, Status.S]' \
  --output table
```

**Expected Output:**
```
-----------------------------------------------------------------
|                           Scan                                |
+----------------------------+----------+----------+------------+
|  prod-devops-john-keypair  | ap-sou..| VALID    | ACTIVE     |
+----------------------------+----------+----------+------------+
```

#### 4. Confirm Email Notification

Check your Gmail inbox for:
- **Subject:** `[KeyGuardian] New EC2 Key Pair Created: prod-devops-john-keypair`
- **Content:** Key details, creator, region, validation status

**Sample Email Preview:**

![KeyGuardian Email Notification](sample_email.png)

#### 5. Test Cleanup Handler (Manual Trigger)

```bash
aws lambda invoke \
  --function-name keyguardian-cleanup-handler \
  --region ap-south-1 \
  --log-type Tail \
  response.json

cat response.json
```

**Expected Output:**
```json
{
  "statusCode": 200,
  "message": "Cleanup completed",
  "deleted_keys": 0,
  "warned_keys": 2
}
```

#### 6. Test Validation Failure (Invalid Key Name)

```bash
aws ec2 create-key-pair \
  --key-name invalid-key-name \
  --region ap-south-1
```

**Expected Results:**
- ✅ Lambda processes event
- ⚠️ Validation fails (naming pattern mismatch)
- ⚠️ Status set to `VALIDATION_FAILED` in DynamoDB
- ⚠️ Alert email sent with validation errors

---

## Operational Commands

### View All Managed Keys

```bash
aws dynamodb scan \
  --table-name keyguardian-audit-log \
  --region ap-south-1 \
  --query 'Items[*].[KeyName.S, Region.S, ValidationStatus.S, Status.S]' \
  --output table
```

### Retrieve a Private Key

```bash
aws secretsmanager get-secret-value \
  --secret-id keyguardian/ec2/ap-south-1/prod-devops-john-keypair \
  --region ap-south-1 \
  --query SecretString \
  --output text > recovered-key.pem

chmod 400 recovered-key.pem
```

### Monitor Lambda Logs

```bash
# Event handler logs
aws logs tail /aws/lambda/keyguardian-event-handler --follow --region ap-south-1

# Cleanup handler logs
aws logs tail /aws/lambda/keyguardian-cleanup-handler --follow --region ap-south-1
```

### Manually Trigger Cleanup

```bash
aws lambda invoke \
  --function-name keyguardian-cleanup-handler \
  --region ap-south-1 \
  response.json && cat response.json
```

### Check CloudTrail Status

```bash
aws cloudtrail get-trail-status \
  --name keyguardian-trail \
  --region ap-south-1
```

---

## Security

KeyGuardian implements multiple layers of security controls. For detailed security documentation, see [SECURITY.md](./SECURITY.md).

**Key Security Features:**
- 🔐 AES-256 encryption for all private keys (AWS KMS)
- 🛡️ Least-privilege IAM roles for Lambda functions
- 📝 Complete audit trail in DynamoDB
- 🚫 No private keys logged to CloudWatch
- ✅ Secrets Manager access restricted to Lambda execution roles only
- 🔒 DynamoDB encryption at rest with KMS
- 📧 Email alerts never include private key material

---

## Cost Estimate

**Monthly AWS Costs (Typical Usage: 10 keys/month):**

| Service | Usage | Cost |
|---------|-------|------|
| CloudTrail | Management events (multi-region) | $2.00 |
| Lambda | 50 invocations/month @ 256MB | $0.01 |
| Secrets Manager | 10 secrets stored | $4.00 |
| DynamoDB | On-demand, <1GB storage | $0.50 |
| KMS | 1 customer-managed key | $1.00 |
| S3 (CloudTrail logs) | <1GB storage | $0.02 |
| EventBridge | <1M events/month | $0.00 |
| **Total** | | **~$7.53/month** |

**Free Tier Eligible:**
- Lambda: 1M free requests/month
- DynamoDB: 25GB free storage
- KMS: 20,000 free requests/month

**Note:** Costs scale linearly with key creation volume. For <5 keys/month, expect **<$3/month**.

---

## Migration from Manual Key Management

If you have existing EC2 key pairs created before KeyGuardian deployment, use the migration script to import them:

```bash
cd scripts
pip install -r requirements.txt

# Dry run (preview only)
python migrate_existing_keypairs.py --all-regions --dry-run

# Import all existing keys across all regions
python migrate_existing_keypairs.py --all-regions

# Import keys from specific region
python migrate_existing_keypairs.py --region ap-south-1
```

**Important Notes:**
- ⚠️ **Private keys for existing key pairs cannot be recovered** (AWS security limitation)
- ✅ Metadata (name, region, fingerprint, creation date) will be imported to DynamoDB
- ✅ Keys will be tracked for lifecycle management (cleanup, alerts)
- ⚠️ Keys without private keys in Secrets Manager will be marked in audit log

---

## Testing

For detailed testing procedures, see [TESTING.md](./TESTING.md).

**Quick Test:**
```bash
# Create test key
aws ec2 create-key-pair --key-name prod-test-demo-keypair --region ap-south-1

# Wait 15 seconds, then verify
aws dynamodb get-item \
  --table-name keyguardian-audit-log \
  --key '{"KeyName": {"S": "prod-test-demo-keypair"}, "Region": {"S": "ap-south-1"}}' \
  --region ap-south-1
```

---

## Troubleshooting

### Lambda Not Triggering

**Problem:** Key pairs created but no Lambda execution.

**Solution:**
```bash
# 1. Verify CloudTrail is logging
aws cloudtrail get-trail-status --name keyguardian-trail --region ap-south-1

# 2. Check EventBridge rule
aws events describe-rule --name keyguardian-key-pair-created --region ap-south-1

# 3. Verify Lambda permissions
aws lambda get-policy --function-name keyguardian-event-handler --region ap-south-1
```

### Gmail Alerts Not Sending

**Problem:** Keys stored but no email received.

**Solution:**
```bash
# 1. Verify Gmail password in Secrets Manager
aws secretsmanager get-secret-value --secret-id keyguardian/gmail-password --region ap-south-1

# 2. Check Lambda logs for SMTP errors
aws logs tail /aws/lambda/keyguardian-event-handler --since 1h --region ap-south-1

# 3. Ensure Gmail App Password (not regular password)
# Generate new at: https://myaccount.google.com/apppasswords
```

### DynamoDB Access Denied

**Problem:** Lambda fails to write to DynamoDB.

**Solution:**
```bash
# 1. Verify IAM role has DynamoDB permissions
aws iam get-role --role-name keyguardian-event-handler-role

# 2. Check table exists
aws dynamodb describe-table --table-name keyguardian-audit-log --region ap-south-1

# 3. Verify Lambda execution role
aws lambda get-function-configuration --function-name keyguardian-event-handler --region ap-south-1
```

### Secrets Manager Errors

**Problem:** Private keys not stored.

**Solution:**
```bash
# 1. Verify KMS key exists and is enabled
aws kms describe-key --key-id alias/keyguardian --region ap-south-1

# 2. Check Lambda has secretsmanager:CreateSecret permission
aws iam list-attached-role-policies --role-name keyguardian-event-handler-role

# 3. Verify no naming conflicts
aws secretsmanager list-secrets --region ap-south-1
```

---

## Cleanup / Uninstall

To completely remove KeyGuardian:

### 1. Delete Test Keys

```bash
aws ec2 delete-key-pair --key-name prod-devops-john-keypair --region ap-south-1
```

### 2. Empty CloudTrail S3 Bucket

```bash
aws s3 rm s3://cloudtrail-logs-ACCOUNT_ID --recursive --region ap-south-1
```

### 3. Destroy Terraform Infrastructure

```bash
cd terraform
terraform destroy -auto-approve
```

### 4. Delete Backend Resources (if using S3 backend)

```bash
cd terraform/backend-setup
terraform destroy -auto-approve
```

### 5. Delete Secrets Manually

```bash
# Delete Gmail password
aws secretsmanager delete-secret \
  --secret-id keyguardian/gmail-password \
  --force-delete-without-recovery \
  --region ap-south-1

# Delete all key pair secrets
aws secretsmanager list-secrets --region ap-south-1 \
  --query 'SecretList[?starts_with(Name, `keyguardian/ec2/`)].Name' \
  --output text | \
  xargs -I {} aws secretsmanager delete-secret \
    --secret-id {} \
    --force-delete-without-recovery \
    --region ap-south-1
```

---

## Project Structure

```
aws-keyguardian/
├── terraform/                          # Infrastructure as Code
│   ├── main.tf                         # Provider configuration
│   ├── variables.tf                    # Input variables
│   ├── outputs.tf                      # Output values
│   ├── versions.tf                     # Terraform & provider versions
│   ├── kms.tf                          # KMS key for encryption
│   ├── secretsmanager.tf               # Secrets Manager configuration
│   ├── dynamodb.tf                     # DynamoDB audit log table
│   ├── lambda.tf                       # Lambda functions & IAM roles
│   ├── eventbridge.tf                  # EventBridge rules
│   ├── cloudtrail.tf                   # CloudTrail trail & S3 bucket
│   ├── terraform.tfvars.example        # Example configuration
│   └── backend-setup/                  # Terraform remote state setup
│       ├── backend.tf                  # S3 bucket & DynamoDB table
│       ├── variables.tf
│       ├── outputs.tf
│       └── terraform.tfvars.example
│
├── lambda/                             # Lambda function code
│   ├── key_event_handler.py            # CreateKeyPair event processor
│   ├── key_cleanup_handler.py          # Scheduled cleanup job
│   ├── gmail_notifier.py               # Gmail SMTP notifications
│   ├── dynamo_logger.py                # DynamoDB audit logging
│   ├── secrets_writer.py               # Secrets Manager operations
│   ├── utils.py                        # Shared utilities (KMS, dates)
│   └── requirements.txt                # Python dependencies
│
├── scripts/                            # Utility scripts
│   ├── migrate_existing_keypairs.py    # Import legacy key pairs
│   ├── requirements.txt                # Script dependencies
│   └── README.md                       # Migration guide
│
├── docs/                               # Documentation
│   ├── DEPLOYMENT.md                   # Detailed deployment guide
│   ├── GMAIL_SETUP.md                  # Gmail App Password setup
│   ├── PROJECT_STRUCTURE.md            # Codebase overview
│   ├── CONFIGURATION_GUIDE.md          # Configuration reference
│   └── QUICK_CONFIG.md                 # Quick start guide
│
├── SECURITY.md                         # Security policy & compliance
├── TESTING.md                          # Testing procedures
├── README.md                           # This file
├── LICENSE                             # MIT License
├── .gitignore                          # Git ignore rules
└── .env.example                        # Environment variables template
```

---

## Challenges & Solutions

During development and deployment, we encountered and resolved several challenges. For detailed learnings, see [Challenges Section](./README.md#-challenges--solutions) in this README.

**Key Lessons:**
- CloudTrail must be enabled before EventBridge integration works
- Lambda reserved environment variables (e.g., `AWS_REGION`) cannot be overridden
- Secrets Manager requires simple names, not ARNs
- S3 bucket versioning requires special deletion handling
- Multi-region trails are essential for global key monitoring

---

## Compliance & Standards

KeyGuardian aligns with multiple security frameworks:

### CIS AWS Foundations Benchmark v1.5
- ✅ **2.1.1** Ensure CloudTrail is enabled in all regions
- ✅ **2.1.2** Ensure CloudTrail log file validation is enabled
- ✅ **2.6** Ensure S3 bucket logging is enabled on CloudTrail bucket
- ✅ **4.3** Ensure a log metric filter exists for root account usage

### SOC 2 Type II
- ✅ **CC6.1** Logical access security controls
- ✅ **CC6.6** Encryption of data at rest
- ✅ **CC7.2** System monitoring and audit logging
- ✅ **CC8.1** Change management controls

### NIST 800-53 Rev 5
- ✅ **AC-2** Account Management (key lifecycle)
- ✅ **AU-2** Audit Events (comprehensive logging)
- ✅ **SC-12** Cryptographic Key Management
- ✅ **SC-28** Protection of Information at Rest

### PCI-DSS v4.0
- ✅ **Requirement 3** Protect stored cardholder data (encryption)
- ✅ **Requirement 10** Log and monitor all access
- ✅ **Requirement 8** Identify and authenticate access

---

## Roadmap

### Planned Features
- [ ] Amazon SES integration (alternative to Gmail SMTP)
- [ ] Slack/Teams webhook notifications
- [ ] CloudWatch Dashboard for key inventory
- [ ] API Gateway for manual key operations
- [ ] AWS Organizations multi-account support
- [ ] Key rotation automation (recreate + replace)
- [ ] AWS Config integration for continuous compliance
- [ ] Terraform Cloud/Enterprise support
- [ ] AWS Systems Manager integration for secure key delivery

---

## Contributing

We welcome contributions! To contribute:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

**Contribution Guidelines:**
- Follow existing code style (Python: PEP 8, Terraform: HashiCorp style)
- Add tests for new features
- Update documentation (README, inline comments)
- Ensure all tests pass before submitting PR

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## Author

**Before You Solutions**  
🌐 Website: [beforeyousolutions.com](https://beforeyousolutions.com)  
📧 Email: contact@beforeyousolutions.com  
📱 GitHub: [@Sumanth12-afk](https://github.com/Sumanth12-afk)

**Repository:** [https://github.com/Sumanth12-afk/aws-keyguardian](https://github.com/Sumanth12-afk/aws-keyguardian)

---

## Support

For questions, issues, or feature requests:
- 🐛 **Bug Reports:** [Open an Issue](https://github.com/Sumanth12-afk/aws-keyguardian/issues)
- 💬 **Discussions:** [GitHub Discussions](https://github.com/Sumanth12-afk/aws-keyguardian/discussions)
- 📧 **Email:** contact@beforeyousolutions.com

---

**KeyGuardian** - Automated EC2 Key Pair Lifecycle Management for AWS  
Built with ❤️ by Before You Solutions
