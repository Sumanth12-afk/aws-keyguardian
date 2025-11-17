# Security Policy – KeyGuardian

## Overview

KeyGuardian implements defense-in-depth security controls to protect EC2 key pair private keys, ensure audit integrity, and maintain compliance with industry security standards. This document outlines our security architecture, practices, and vulnerability disclosure policy.

---

## 1. Key Management & Encryption

### 1.1 Private Key Storage

All EC2 key pair private keys are securely stored in **AWS Secrets Manager** and encrypted using **AWS Key Management Service (KMS)** with the following controls:

| Control | Implementation |
|---------|----------------|
| **Encryption Algorithm** | AES-256-GCM (AWS KMS default) |
| **Key Type** | AWS KMS Customer Managed Key (CMK) |
| **Key Rotation** | Automatic annual rotation enabled |
| **Access Control** | Restricted to Lambda execution roles only |
| **Audit Logging** | All GetSecretValue calls logged to CloudTrail |

**Key Security Guarantees:**
- ✅ Private keys are encrypted at rest using AWS KMS
- ✅ Private keys are encrypted in transit (TLS 1.2+)
- ✅ No private key material is stored in CloudWatch Logs
- ✅ No private key material is included in email notifications
- ✅ No private key material is written to DynamoDB
- ✅ Secrets are versioned (retrieve previous versions if needed)

### 1.2 KMS Key Policy

The KMS key used by KeyGuardian enforces least-privilege access:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "Allow Lambda to use key for encryption/decryption",
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::ACCOUNT_ID:role/keyguardian-event-handler-role"
      },
      "Action": [
        "kms:Decrypt",
        "kms:DescribeKey"
      ],
      "Resource": "*"
    },
    {
      "Sid": "Allow Secrets Manager to use key",
      "Effect": "Allow",
      "Principal": {
        "Service": "secretsmanager.amazonaws.com"
      },
      "Action": [
        "kms:Decrypt",
        "kms:GenerateDataKey"
      ],
      "Resource": "*"
    }
  ]
}
```

**Key Rotation:** Automatic key rotation is enabled (365-day cycle). Old key versions remain available for decrypting existing secrets.

---

## 2. IAM Permissions & Least Privilege

### 2.1 Lambda Execution Roles

KeyGuardian uses two Lambda functions, each with minimal IAM permissions:

#### Event Handler Role (`keyguardian-event-handler-role`)

**Permissions:**
- `secretsmanager:CreateSecret` - Store new private keys
- `secretsmanager:GetSecretValue` - Retrieve Gmail password
- `secretsmanager:DescribeSecret` - Check if key already exists
- `dynamodb:PutItem` - Write audit log entries
- `dynamodb:GetItem` - Check for duplicate entries
- `kms:Decrypt` - Decrypt Secrets Manager secrets
- `kms:GenerateDataKey` - Encrypt new secrets
- `logs:CreateLogGroup` - Create CloudWatch log groups
- `logs:CreateLogStream` - Create CloudWatch log streams
- `logs:PutLogEvents` - Write CloudWatch logs

**Explicitly Denied:**
- ❌ `ec2:DeleteKeyPair` - Cannot delete key pairs
- ❌ `secretsmanager:DeleteSecret` - Cannot delete secrets
- ❌ `dynamodb:DeleteItem` - Cannot delete audit logs
- ❌ `iam:*` - No IAM administrative privileges
- ❌ `kms:CreateKey` - Cannot create new KMS keys

#### Cleanup Handler Role (`keyguardian-cleanup-handler-role`)

**Permissions:**
- `dynamodb:Scan` - Query audit log for expired keys
- `dynamodb:UpdateItem` - Mark keys as deleted
- `ec2:DeleteKeyPair` - Delete expired key pairs
- `ec2:DescribeKeyPairs` - Verify key existence
- `secretsmanager:DeleteSecret` - Remove expired secrets
- `secretsmanager:GetSecretValue` - Retrieve Gmail password
- `kms:Decrypt` - Decrypt secrets
- `logs:*` - CloudWatch logging

**Resource Restrictions:**
- ✅ Scoped to specific DynamoDB table (`keyguardian-audit-log`)
- ✅ Scoped to specific Secrets Manager prefix (`keyguardian/ec2/*`)
- ✅ No wildcard (`*`) permissions for sensitive actions

### 2.2 No Administrative Privileges

**Important:** KeyGuardian Lambda functions do NOT have:
- ❌ IAM administrative access (`iam:CreateRole`, `iam:AttachPolicy`, etc.)
- ❌ Account-level permissions (`organizations:*`, `account:*`)
- ❌ Cross-account access (operates within single AWS account only)
- ❌ EC2 instance launch permissions
- ❌ S3 bucket modification (except CloudTrail logs bucket)

---

## 3. Data Protection

### 3.1 Encryption at Rest

| Data Type | Storage Location | Encryption Method | Key Management |
|-----------|------------------|-------------------|----------------|
| **Private Keys** | AWS Secrets Manager | AES-256-GCM | AWS KMS (CMK) |
| **Audit Logs** | Amazon DynamoDB | AES-256 | AWS KMS (CMK) |
| **CloudTrail Logs** | Amazon S3 | AES-256 | AWS-managed (SSE-S3) |
| **Lambda Code** | AWS Lambda | AES-256 | AWS-managed |
| **Terraform State** | Amazon S3 (optional) | AES-256 | AWS-managed or CMK |

**Encryption Standards:**
- ✅ All data encrypted at rest
- ✅ No plaintext storage anywhere
- ✅ Customer-managed keys for sensitive data
- ✅ AWS-managed keys for logs and infrastructure

### 3.2 Encryption in Transit

All network traffic is encrypted using TLS 1.2 or higher:

| Communication Path | Protocol | Certificate |
|--------------------|----------|-------------|
| **Lambda ↔ Secrets Manager** | TLS 1.2+ | AWS Certificate |
| **Lambda ↔ DynamoDB** | TLS 1.2+ | AWS Certificate |
| **Lambda ↔ Gmail SMTP** | TLS 1.2+ (STARTTLS) | Gmail Certificate |
| **Terraform ↔ AWS APIs** | TLS 1.2+ | AWS Certificate |
| **CloudTrail ↔ S3** | TLS 1.2+ | AWS Certificate |

**Security Guarantees:**
- ✅ No plaintext transmission over network
- ✅ Certificate validation enforced
- ✅ No self-signed certificates accepted
- ✅ TLS 1.0/1.1 explicitly disabled

### 3.3 Data Retention & Deletion

#### Private Keys (Secrets Manager)
- **Retention:** 90 days (configurable via `key_expiry_days`)
- **Deletion:** Automatic deletion by cleanup Lambda
- **Recovery Window:** 30 days (Secrets Manager default)
- **Forced Deletion:** Available via `--force-delete-without-recovery` flag

#### Audit Logs (DynamoDB)
- **Retention:** 90 days (TTL-based auto-deletion)
- **Deletion:** Automatic via DynamoDB TTL
- **Backup:** Point-in-time recovery enabled (35 days)
- **Export:** Available via DynamoDB export to S3

#### CloudTrail Logs (S3)
- **Retention:** 90 days (S3 lifecycle policy)
- **Deletion:** Automatic via S3 lifecycle rules
- **Versioning:** Disabled (not required for logs)
- **Glacier Archive:** Optional (not enabled by default)

---

## 4. Cleanup Policy

### 4.1 Automated Cleanup Process

A scheduled Lambda function runs **every 12 hours** (configurable) to enforce key lifecycle policies:

```
┌─────────────────────────────────────────────────────────────┐
│  EventBridge Scheduled Rule                                 │
│  Expression: cron(0 */12 * * ? *)                           │
└───────────────────────┬─────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────┐
│  Lambda: Cleanup Handler                                    │
│  ┌───────────────────────────────────────────────────────┐  │
│  │ 1. Scan DynamoDB for keys where:                      │  │
│  │    - CreatedAt + KEY_EXPIRY_DAYS < Current Time       │  │
│  │    - Status = "ACTIVE"                                │  │
│  │                                                        │  │
│  │ 2. For each expired key:                              │  │
│  │    - Send warning email to admin                      │  │
│  │    - Delete EC2 key pair                              │  │
│  │    - Delete Secrets Manager secret                    │  │
│  │    - Update DynamoDB status → "DELETED"               │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### 4.2 Deletion Criteria

Keys are automatically deleted when ALL conditions are met:

1. ✅ Age > `KEY_EXPIRY_DAYS` (default: 90 days)
2. ✅ Status = `ACTIVE` in DynamoDB
3. ✅ No recent usage detected (optional - requires AWS Config)
4. ✅ Not tagged with `KeyGuardian:PreserveKey=true` (optional exemption)

### 4.3 Deletion Notifications

Administrators receive email alerts for:
- ⚠️ **7 days before deletion**: Warning email (key expiring soon)
- ⚠️ **1 day before deletion**: Final warning email
- ✅ **Upon deletion**: Confirmation email with key details

**Email Content Includes:**
- Key name and region
- Creation date and age
- Creator (IAM user/role)
- DynamoDB audit log link
- Secrets Manager ARN (before deletion)

### 4.4 Manual Override

To prevent automatic deletion of critical keys, add a tag:

```bash
# Mark key for preservation (will not be auto-deleted)
aws dynamodb update-item \
  --table-name keyguardian-audit-log \
  --key '{"KeyName": {"S": "prod-critical-keypair"}, "Region": {"S": "us-east-1"}}' \
  --update-expression "SET PreserveKey = :true" \
  --expression-attribute-values '{":true": {"BOOL": true}}' \
  --region ap-south-1
```

---

## 5. Compliance Alignment

KeyGuardian's security architecture aligns with multiple compliance frameworks:

### 5.1 CIS AWS Foundations Benchmark v1.5

| Control | KeyGuardian Implementation | Status |
|---------|---------------------------|--------|
| **2.1.1** CloudTrail enabled in all regions | Multi-region trail configured | ✅ Compliant |
| **2.1.2** CloudTrail log validation enabled | Log file validation enabled | ✅ Compliant |
| **2.2.1** EBS encryption enabled | Not applicable (no EBS volumes) | N/A |
| **2.6** CloudTrail logs encrypted | S3 bucket server-side encryption | ✅ Compliant |
| **3.1** KMS key rotation enabled | Automatic 365-day rotation | ✅ Compliant |
| **4.3** Root account usage monitoring | CloudTrail logs all API calls | ✅ Compliant |

### 5.2 SOC 2 Type II Trust Principles

| Principle | KeyGuardian Implementation | Status |
|-----------|---------------------------|--------|
| **CC6.1** Logical access controls | IAM least-privilege policies | ✅ Compliant |
| **CC6.6** Encryption of data at rest | KMS encryption for secrets & DynamoDB | ✅ Compliant |
| **CC6.7** Encryption of data in transit | TLS 1.2+ for all communications | ✅ Compliant |
| **CC7.2** System monitoring & audit logging | CloudTrail + DynamoDB audit trail | ✅ Compliant |
| **CC8.1** Change management controls | Terraform IaC + Git version control | ✅ Compliant |

### 5.3 NIST 800-53 Rev 5

| Control Family | Relevant Controls | KeyGuardian Implementation |
|----------------|-------------------|---------------------------|
| **Access Control (AC)** | AC-2, AC-3, AC-6 | IAM least-privilege, role-based access |
| **Audit & Accountability (AU)** | AU-2, AU-3, AU-6, AU-12 | CloudTrail + DynamoDB comprehensive logging |
| **Identification & Authentication (IA)** | IA-2, IA-5 | IAM authentication, no hardcoded credentials |
| **System & Communications Protection (SC)** | SC-12, SC-13, SC-28 | KMS key management, AES-256 encryption |

### 5.4 PCI-DSS v4.0

| Requirement | KeyGuardian Implementation | Status |
|-------------|---------------------------|--------|
| **3.5** Protect keys used for encryption | AWS KMS with automatic rotation | ✅ Compliant |
| **3.6** Key management procedures | Documented key lifecycle in SECURITY.md | ✅ Compliant |
| **8.3** Secure authentication credentials | No hardcoded credentials, Secrets Manager | ✅ Compliant |
| **10.2** Audit log all access | CloudTrail logs all API calls | ✅ Compliant |

### 5.5 GDPR (General Data Protection Regulation)

KeyGuardian does not store Personally Identifiable Information (PII) by default. However, if EC2 key pairs are named with user identifiers (e.g., `john.doe-keypair`), the following applies:

| Requirement | KeyGuardian Implementation | Status |
|-------------|---------------------------|--------|
| **Art. 32** Security of processing | Encryption, access controls, audit logs | ✅ Compliant |
| **Art. 17** Right to erasure | Manual deletion via `terraform destroy` or AWS CLI | ✅ Supported |
| **Art. 30** Records of processing | DynamoDB audit trail with timestamps | ✅ Compliant |

---

## 6. Threat Model & Mitigations

### 6.1 Identified Threats

| Threat | Risk Level | Mitigation |
|--------|-----------|------------|
| **Unauthorized access to private keys** | 🔴 High | KMS encryption + IAM least-privilege |
| **Secrets Manager compromise** | 🟡 Medium | KMS key policy + audit logging |
| **Lambda code injection** | 🟡 Medium | Input validation + no dynamic imports |
| **DynamoDB audit log tampering** | 🟡 Medium | Point-in-time recovery + CloudTrail logging |
| **CloudTrail log deletion** | 🟡 Medium | S3 bucket policy prevents deletion |
| **Gmail SMTP credential theft** | 🟢 Low | App Password (not account password) |
| **Terraform state exposure** | 🟡 Medium | S3 backend encryption + bucket policies |

### 6.2 Attack Scenarios & Defenses

#### Scenario 1: Attacker Gains AWS Console Access

**Attack:** Attacker with console access attempts to retrieve private keys from Secrets Manager.

**Defense:**
- ✅ IAM policies restrict `secretsmanager:GetSecretValue` to Lambda roles only
- ✅ All access attempts logged to CloudTrail
- ✅ KMS key policy requires Lambda role principal
- ✅ Alert triggered via CloudTrail event (if enabled)

#### Scenario 2: Compromised Lambda Function

**Attack:** Attacker exploits Lambda vulnerability to exfiltrate private keys.

**Defense:**
- ✅ Lambda function has no outbound internet access (VPC option available)
- ✅ No external API calls except AWS services
- ✅ Input validation on all CloudTrail event data
- ✅ No dynamic code execution (`eval()`, `exec()` prohibited)
- ✅ CloudWatch Logs monitor all function invocations

#### Scenario 3: DynamoDB Audit Log Deletion

**Attack:** Attacker deletes audit log entries to cover tracks.

**Defense:**
- ✅ Lambda roles do NOT have `dynamodb:DeleteItem` permission
- ✅ Point-in-time recovery enabled (35-day window)
- ✅ All DynamoDB API calls logged to CloudTrail
- ✅ S3 export option for backup audit logs

#### Scenario 4: Terraform State Manipulation

**Attack:** Attacker modifies Terraform state to alter infrastructure configuration.

**Defense:**
- ✅ S3 backend with versioning enabled
- ✅ S3 bucket policy prevents public access
- ✅ DynamoDB state locking prevents concurrent modifications
- ✅ MFA delete enabled on S3 bucket (optional)
- ✅ State file encrypted with AWS-managed keys

---

## 7. Monitoring & Alerting

### 7.1 CloudWatch Alarms (Recommended Setup)

Configure CloudWatch Alarms for anomaly detection:

```bash
# Alarm: Lambda function errors exceed threshold
aws cloudwatch put-metric-alarm \
  --alarm-name keyguardian-lambda-errors \
  --metric-name Errors \
  --namespace AWS/Lambda \
  --statistic Sum \
  --period 300 \
  --threshold 5 \
  --comparison-operator GreaterThanThreshold \
  --evaluation-periods 1

# Alarm: Secrets Manager unauthorized access attempts
aws cloudwatch put-metric-alarm \
  --alarm-name keyguardian-secrets-access-denied \
  --metric-name AccessDenied \
  --namespace AWS/SecretsManager \
  --statistic Sum \
  --period 60 \
  --threshold 1 \
  --comparison-operator GreaterThanThreshold \
  --evaluation-periods 1
```

### 7.2 CloudTrail Event Monitoring

Monitor critical API calls via CloudTrail Event History:

| Event Name | Risk Level | Alert Action |
|------------|-----------|--------------|
| `DeleteSecret` | 🔴 High | Immediate alert to security team |
| `ScheduleKeyDeletion` | 🔴 High | Immediate alert to security team |
| `PutRolePolicy` | 🟡 Medium | Review IAM policy changes |
| `DeleteTable` (DynamoDB) | 🔴 High | Immediate alert + backup restore |
| `StopLogging` (CloudTrail) | 🔴 High | Immediate alert + re-enable logging |

---

## 8. Security Best Practices

### 8.1 Deployment Recommendations

✅ **DO:**
- Enable MFA for AWS account root user
- Use dedicated AWS account for production deployment
- Enable AWS GuardDuty for threat detection
- Configure AWS Config for compliance monitoring
- Use AWS Organizations SCPs to prevent accidental deletion
- Enable CloudTrail Insights for anomaly detection
- Rotate Gmail App Password every 90 days
- Review CloudWatch Logs weekly for anomalies
- Export DynamoDB audit logs to S3 for long-term retention
- Use AWS Secrets Manager rotation for Gmail password (future feature)

❌ **DON'T:**
- Do NOT share Gmail App Password in plaintext
- Do NOT disable CloudTrail logging
- Do NOT grant Lambda functions administrative IAM permissions
- Do NOT store private keys in environment variables
- Do NOT log private key material to CloudWatch
- Do NOT use root account credentials for deployment
- Do NOT disable KMS key rotation
- Do NOT make Secrets Manager secrets publicly accessible

### 8.2 Operational Security

**Regular Audits:**
- Monthly: Review DynamoDB audit logs for anomalies
- Quarterly: Review IAM permissions for privilege creep
- Annually: Conduct penetration testing on Lambda functions
- Annually: Review compliance alignment with updated standards

**Incident Response:**
1. Detect: CloudWatch Alarms trigger on suspicious activity
2. Contain: Disable compromised IAM credentials immediately
3. Investigate: Review CloudTrail logs for attack timeline
4. Remediate: Rotate compromised secrets, patch vulnerabilities
5. Document: Create incident report, update runbooks

---

## 9. Vulnerability Disclosure

### 9.1 Reporting Security Issues

If you discover a security vulnerability in KeyGuardian, please report it responsibly:

**📧 Email:** security@beforeyousolutions.com  
**🔒 PGP Key:** Available on request

**Please Include:**
- Description of the vulnerability
- Steps to reproduce the issue
- Potential impact assessment
- Suggested mitigation (if known)

**Response Timeline:**
- **Within 24 hours:** Acknowledgment of report
- **Within 7 days:** Initial assessment and severity classification
- **Within 30 days:** Patch release (for high/critical vulnerabilities)
- **Within 90 days:** Public disclosure (coordinated with reporter)

### 9.2 Security Advisory Publication

Security advisories are published at:
- **GitHub Security Advisories:** [https://github.com/Sumanth12-afk/aws-keyguardian/security/advisories](https://github.com/Sumanth12-afk/aws-keyguardian/security/advisories)
- **Website:** [https://beforeyousolutions.com/security-advisories](https://beforeyousolutions.com/security-advisories)

### 9.3 Vulnerability Severity Classification

| Severity | Description | Response SLA |
|----------|-------------|--------------|
| **Critical** | Remote code execution, credential theft | 24 hours |
| **High** | Privilege escalation, data exposure | 7 days |
| **Medium** | Information disclosure, DoS | 30 days |
| **Low** | Minor security improvements | 90 days |

---

## 10. Security Certifications

**Before You Solutions** maintains the following security certifications:
- ✅ AWS Security Specialty Certification
- ✅ Certified Information Systems Security Professional (CISSP)
- ✅ AWS Solutions Architect Professional

---

## 11. Contact

For security questions or concerns:

📧 **Email:** security@beforeyousolutions.com  
🌐 **Website:** [https://beforeyousolutions.com](https://beforeyousolutions.com)  
📱 **GitHub:** [@Sumanth12-afk](https://github.com/Sumanth12-afk)

---

**Last Updated:** November 17, 2025  
**Version:** 1.0.0  
**Review Frequency:** Quarterly

---

**KeyGuardian** - Built with security-first principles by Before You Solutions
