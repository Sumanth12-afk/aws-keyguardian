# KeyGuardian Project Structure

## 📁 Directory Layout

```
Key_Guardian/
│
├── terraform/                          # Infrastructure as Code
│   ├── main.tf                        # AWS provider configuration
│   ├── versions.tf                    # Terraform version and providers
│   ├── variables.tf                   # Variable definitions
│   ├── outputs.tf                     # Output values
│   ├── lambda.tf                      # Lambda functions and IAM roles
│   ├── dynamodb.tf                    # DynamoDB audit log table
│   ├── eventbridge.tf                 # EventBridge rules and targets
│   ├── secretsmanager.tf              # Secrets Manager resources
│   ├── kms.tf                         # KMS key for encryption
│   └── terraform.tfvars.example       # Example Terraform variables
│
├── lambda/                             # Lambda function code
│   ├── key_event_handler.py           # Main event handler (CreateKeyPair)
│   ├── key_cleanup_handler.py         # Scheduled cleanup job
│   ├── gmail_notifier.py              # Gmail SMTP alert system
│   ├── dynamo_logger.py               # DynamoDB audit logging
│   ├── secrets_writer.py              # Secrets Manager operations
│   ├── utils.py                       # Utility functions (KMS, validation)
│   └── requirements.txt                # Python dependencies
│
├── README.md                           # Main documentation
├── SECURITY.md                         # Security best practices
├── DEPLOYMENT.md                       # Step-by-step deployment guide
├── PROJECT_STRUCTURE.md                # This file
└── .gitignore                          # Git ignore rules
```

## 🔧 Component Overview

### Terraform Infrastructure

1. **main.tf**: AWS provider configuration with default tags
2. **versions.tf**: Terraform and provider version constraints, S3 backend config
3. **variables.tf**: All configurable variables (region, Gmail, expiry days, etc.)
4. **outputs.tf**: Important resource ARNs and identifiers
5. **lambda.tf**: 
   - Two Lambda functions (event handler, cleanup handler)
   - IAM roles and policies with least privilege
   - Lambda deployment package creation
6. **dynamodb.tf**: Audit log table with TTL, encryption, PITR
7. **eventbridge.tf**: 
   - CloudTrail event capture rule
   - Scheduled cleanup rule (cron)
   - Lambda invocation permissions
8. **secretsmanager.tf**: Gmail password secret (value set manually)
9. **kms.tf**: Customer-managed KMS key with rotation enabled

### Lambda Functions

1. **key_event_handler.py**: 
   - Triggered by EventBridge on CreateKeyPair
   - Validates naming convention
   - Stores private key in Secrets Manager
   - Logs to DynamoDB
   - Sends Gmail alert

2. **key_cleanup_handler.py**:
   - Runs on schedule (daily)
   - Finds expired key pairs (>90 days)
   - Deletes from EC2, Secrets Manager, DynamoDB
   - Sends deletion alerts

3. **gmail_notifier.py**:
   - SMTP email sending via Gmail
   - HTML and plain text emails
   - Three alert types: creation, expiry, deletion

4. **dynamo_logger.py**:
   - Audit log operations
   - TTL calculation
   - Status updates
   - Expired key pair queries

5. **secrets_writer.py**:
   - Store private keys in Secrets Manager
   - KMS encryption
   - Secret deletion

6. **utils.py**:
   - KMS key retrieval
   - Gmail password retrieval
   - Naming validation
   - Event parsing
   - Date/time utilities

## 🔄 Data Flow

### Key Pair Creation Flow

```
1. User creates EC2 key pair (API/CLI)
   ↓
2. CloudTrail logs CreateKeyPair event
   ↓
3. EventBridge captures event
   ↓
4. Lambda (key_event_handler) triggered
   ↓
5. Validate naming convention
   ↓
6. Store private key in Secrets Manager (KMS encrypted)
   ↓
7. Log metadata to DynamoDB
   ↓
8. Send Gmail alert
```

### Cleanup Flow

```
1. EventBridge cron triggers (daily 2 AM UTC)
   ↓
2. Lambda (key_cleanup_handler) triggered
   ↓
3. Query DynamoDB for expired keys
   ↓
4. For each expired key:
   - Delete from EC2
   - Delete from Secrets Manager
   - Delete from DynamoDB
   - Send deletion alert
```

## 🔐 Security Components

- **KMS**: Customer-managed key for Secrets Manager encryption
- **IAM**: Least-privilege roles for Lambda functions
- **Secrets Manager**: Gmail password storage (encrypted)
- **DynamoDB**: Server-side encryption with KMS
- **CloudWatch Logs**: Encrypted at rest (AWS-managed)

## 📊 AWS Resources Created

| Resource Type | Count | Names |
|--------------|-------|-------|
| Lambda Functions | 2 | `keyguardian-event-handler`, `keyguardian-cleanup-handler` |
| IAM Roles | 2 | `keyguardian-event-handler-role`, `keyguardian-cleanup-handler-role` |
| DynamoDB Tables | 1 | `keyguardian-audit-log` |
| KMS Keys | 1 | `alias/keyguardian` |
| Secrets Manager Secrets | 1 | `keyguardian/gmail-password` (pre-created) |
| EventBridge Rules | 2 | `keyguardian-key-pair-created`, `keyguardian-cleanup-schedule` |

## 🚀 Deployment Order

1. **Pre-deployment**: Create Gmail password secret in Secrets Manager
2. **Terraform Init**: Initialize Terraform backend
3. **Terraform Plan**: Review changes
4. **Terraform Apply**: Deploy infrastructure
5. **Verification**: Test key pair creation
6. **Monitoring**: Set up CloudWatch alarms

## 📝 Configuration Files

- **terraform.tfvars**: User-specific configuration (not in git)
- **terraform.tfvars.example**: Template for configuration
- **.env.example**: Environment variables template (optional)
- **.gitignore**: Excludes secrets, state files, build artifacts

## 🧪 Testing Strategy

1. **Unit Tests**: Test individual Lambda functions locally
2. **Integration Tests**: Test with real AWS resources
3. **End-to-End Tests**: Create key pairs and verify full flow
4. **Cleanup Tests**: Verify expired key deletion

## 📈 Monitoring Points

- Lambda function invocations and errors
- DynamoDB read/write capacity
- Secrets Manager API calls
- KMS key usage
- Gmail alert delivery
- EventBridge rule matches

## 🔄 Maintenance

- **Gmail Password Rotation**: Every 90 days
- **KMS Key Rotation**: Automatic (enabled)
- **Terraform Updates**: Re-run `terraform apply`
- **Lambda Code Updates**: Automatic via Terraform
- **Audit Log Review**: Monthly review of DynamoDB logs

---

For detailed information, see:
- [README.md](README.md) - Main documentation
- [DEPLOYMENT.md](DEPLOYMENT.md) - Deployment instructions
- [SECURITY.md](SECURITY.md) - Security best practices

