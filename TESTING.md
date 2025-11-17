# Testing Guide – KeyGuardian

This document provides comprehensive testing procedures to validate KeyGuardian's functionality, security controls, and compliance with design specifications.

---

## Table of Contents

1. [Pre-Deployment Testing](#1-pre-deployment-testing)
2. [Post-Deployment Validation](#2-post-deployment-validation)
3. [Functional Testing](#3-functional-testing)
4. [Security Testing](#4-security-testing)
5. [Performance Testing](#5-performance-testing)
6. [Compliance Testing](#6-compliance-testing)
7. [Disaster Recovery Testing](#7-disaster-recovery-testing)
8. [Automated Testing](#8-automated-testing)

---

## 1. Pre-Deployment Testing

### 1.1 Terraform Configuration Validation

Before deploying, validate Terraform configuration syntax and plan:

```bash
cd terraform

# Validate Terraform syntax
terraform validate

# Check formatting
terraform fmt -check

# Generate execution plan
terraform plan -out=tfplan

# Review plan output (expected: ~23 resources)
terraform show tfplan
```

**Expected Output:**
```
Success! The configuration is valid.
Plan: 23 to add, 0 to change, 0 to destroy.
```

### 1.2 AWS Credentials Verification

```bash
# Verify AWS CLI configuration
aws sts get-caller-identity

# Check account ID and region
aws sts get-caller-identity --query Account --output text
aws configure get region
```

**Expected Output:**
```json
{
    "UserId": "AIDAXXXXXXXXXXXXXXXXX",
    "Account": "123456789012",
    "Arn": "arn:aws:iam::123456789012:user/your-username"
}
```

### 1.3 Prerequisites Checklist

| Prerequisite | Command | Expected Status |
|--------------|---------|----------------|
| **Terraform Installed** | `terraform version` | v1.3.0 or higher |
| **AWS CLI Installed** | `aws --version` | v2.0.0 or higher |
| **Python Installed** | `python --version` | v3.11 or higher |
| **Gmail App Password** | Manual verification | 16-character password |
| **IAM Permissions** | `aws iam get-user` | Administrative or sufficient permissions |

---

## 2. Post-Deployment Validation

### 2.1 Infrastructure Verification

After running `terraform apply`, verify all resources were created:

```bash
# Verify Lambda functions
aws lambda list-functions \
  --query "Functions[?contains(FunctionName, 'keyguardian')].[FunctionName, Runtime, State]" \
  --output table \
  --region ap-south-1
```

**Expected Output:**
```
--------------------------------------------------------------
|                      ListFunctions                         |
+-----------------------------------+------------+-----------+
|  keyguardian-event-handler        | python3.11 | Active    |
|  keyguardian-cleanup-handler      | python3.11 | Active    |
+-----------------------------------+------------+-----------+
```

```bash
# Verify DynamoDB table
aws dynamodb describe-table \
  --table-name keyguardian-audit-log \
  --region ap-south-1 \
  --query 'Table.[TableName, TableStatus, ItemCount]' \
  --output table
```

**Expected Output:**
```
------------------------------------
|          DescribeTable           |
+-------------------------+--------+
|  keyguardian-audit-log  | ACTIVE | 0 |
+-------------------------+--------+
```

```bash
# Verify EventBridge rules
aws events list-rules \
  --region ap-south-1 \
  --query "Rules[?contains(Name, 'keyguardian')].[Name, State, ScheduleExpression]" \
  --output table
```

**Expected Output:**
```
---------------------------------------------------------
|                      ListRules                        |
+----------------------------------+---------+-----------+
|  keyguardian-key-pair-created    | ENABLED | None      |
|  keyguardian-cleanup-schedule    | ENABLED | cron(...) |
+----------------------------------+---------+-----------+
```

```bash
# Verify CloudTrail
aws cloudtrail get-trail-status \
  --name keyguardian-trail \
  --region ap-south-1 \
  --query '[IsLogging, LatestDeliveryTime]' \
  --output table
```

**Expected Output:**
```
-----------------------------
|      GetTrailStatus       |
+---------+------------------+
|  true   | 2025-11-17T...   |
+---------+------------------+
```

```bash
# Verify KMS key
aws kms describe-key \
  --key-id alias/keyguardian \
  --region ap-south-1 \
  --query 'KeyMetadata.[KeyId, Enabled, KeyState]' \
  --output table
```

**Expected Output:**
```
--------------------------------------
|            DescribeKey             |
+--------------------+--------+-------+
|  <key-id>          | true   | Enabled |
+--------------------+--------+-------+
```

### 2.2 Secrets Manager Verification

```bash
# Verify Gmail password secret exists
aws secretsmanager describe-secret \
  --secret-id keyguardian/gmail-password \
  --region ap-south-1 \
  --query '[Name, ARN, CreatedDate]' \
  --output table
```

**Expected Output:**
```
---------------------------------------------------
|                 DescribeSecret                   |
+----------------------------+---------------------+
|  keyguardian/gmail-password| arn:aws:...         |
|  2025-11-17T...            |                     |
+----------------------------+---------------------+
```

---

## 3. Functional Testing

### 3.1 Key Creation Detection Test

**Objective:** Verify Lambda detects new key pair creation and processes it correctly.

**Test Steps:**

1. Create a test EC2 key pair with valid naming:

```bash
aws ec2 create-key-pair \
  --key-name prod-devops-test-keypair \
  --region ap-south-1 \
  --query 'KeyMaterial' \
  --output text > test-key.pem

chmod 400 test-key.pem
```

2. Wait 15 seconds for CloudTrail → EventBridge → Lambda processing.

3. Verify Lambda execution:

```bash
aws logs tail /aws/lambda/keyguardian-event-handler \
  --since 5m \
  --region ap-south-1 \
  --filter-pattern "prod-devops-test-keypair"
```

**Expected Log Output:**
```
2025-11-17T10:15:30.000Z [INFO] Processing key pair creation: prod-devops-test-keypair in ap-south-1
2025-11-17T10:15:31.000Z [INFO] Stored private key in Secrets Manager: arn:aws:secretsmanager:...
2025-11-17T10:15:32.000Z [INFO] Logged key pair to DynamoDB: prod-devops-test-keypair
2025-11-17T10:15:33.000Z [INFO] Sent alert email for key pair: prod-devops-test-keypair
```

4. Verify Secrets Manager storage:

```bash
aws secretsmanager get-secret-value \
  --secret-id keyguardian/ec2/ap-south-1/prod-devops-test-keypair \
  --region ap-south-1 \
  --query 'ARN' \
  --output text
```

**Expected Output:**
```
arn:aws:secretsmanager:ap-south-1:123456789012:secret:keyguardian/ec2/ap-south-1/prod-devops-test-keypair-AbCdEf
```

5. Verify DynamoDB entry:

```bash
aws dynamodb get-item \
  --table-name keyguardian-audit-log \
  --key '{"KeyName": {"S": "prod-devops-test-keypair"}, "Region": {"S": "ap-south-1"}}' \
  --region ap-south-1 \
  --query 'Item.[ValidationStatus.S, Status.S, CreatedAt.S]' \
  --output table
```

**Expected Output:**
```
---------------------------------------------
|                 GetItem                   |
+-----------+--------+-----------------------+
|  VALID    | ACTIVE | 2025-11-17T10:15:30Z  |
+-----------+--------+-----------------------+
```

6. Check email inbox for notification.

**✅ Test Pass Criteria:**
- Lambda logs show successful processing
- Private key stored in Secrets Manager
- Audit log entry exists in DynamoDB
- Email notification received

---

### 3.2 Validation Failure Test

**Objective:** Verify invalid key names are flagged correctly.

**Test Steps:**

1. Create key pair with invalid naming (no pattern match):

```bash
aws ec2 create-key-pair \
  --key-name invalid-key-name \
  --region ap-south-1
```

2. Wait 15 seconds, then check DynamoDB:

```bash
aws dynamodb get-item \
  --table-name keyguardian-audit-log \
  --key '{"KeyName": {"S": "invalid-key-name"}, "Region": {"S": "ap-south-1"}}' \
  --region ap-south-1 \
  --query 'Item.ValidationStatus.S' \
  --output text
```

**Expected Output:**
```
VALIDATION_FAILED
```

3. Verify email alert mentions validation failure.

**✅ Test Pass Criteria:**
- DynamoDB entry has `ValidationStatus = VALIDATION_FAILED`
- Email alert includes validation error details
- Private key still stored (but flagged)

---

### 3.3 Multi-Region Test

**Objective:** Verify CloudTrail captures events from all regions.

**Test Steps:**

1. Create key pair in different region:

```bash
aws ec2 create-key-pair \
  --key-name prod-devops-useast-keypair \
  --region us-east-1 \
  --query 'KeyMaterial' \
  --output text > test-key-useast.pem
```

2. Wait 20 seconds (multi-region processing may take longer).

3. Verify DynamoDB entry:

```bash
aws dynamodb get-item \
  --table-name keyguardian-audit-log \
  --key '{"KeyName": {"S": "prod-devops-useast-keypair"}, "Region": {"S": "us-east-1"}}' \
  --region ap-south-1
```

**Expected Output:** Entry exists with `Region = us-east-1`.

4. Verify Secrets Manager (should be in ap-south-1 with region prefix):

```bash
aws secretsmanager get-secret-value \
  --secret-id keyguardian/ec2/us-east-1/prod-devops-useast-keypair \
  --region ap-south-1 \
  --query 'ARN'
```

**✅ Test Pass Criteria:**
- Key created in us-east-1 is detected
- Audit log stored in ap-south-1 DynamoDB
- Secret stored in ap-south-1 Secrets Manager with region prefix

---

### 3.4 Cleanup Handler Test

**Objective:** Verify scheduled cleanup Lambda deletes expired keys.

**Test Steps:**

1. Manually create an expired key entry in DynamoDB (backdated):

```bash
# Create key pair
aws ec2 create-key-pair \
  --key-name prod-devops-expired-keypair \
  --region ap-south-1

# Manually update DynamoDB CreatedAt to 100 days ago (Unix timestamp)
EXPIRED_TIMESTAMP=$(date -u -d "100 days ago" +%s)
aws dynamodb update-item \
  --table-name keyguardian-audit-log \
  --key '{"KeyName": {"S": "prod-devops-expired-keypair"}, "Region": {"S": "ap-south-1"}}' \
  --update-expression "SET CreatedAt = :ts" \
  --expression-attribute-values "{\":ts\": {\"N\": \"$EXPIRED_TIMESTAMP\"}}" \
  --region ap-south-1
```

2. Manually invoke cleanup Lambda:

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
  "message": "Cleanup completed successfully",
  "deleted_keys": 1,
  "deleted_key_names": ["prod-devops-expired-keypair"]
}
```

3. Verify key deleted from EC2:

```bash
aws ec2 describe-key-pairs \
  --key-names prod-devops-expired-keypair \
  --region ap-south-1
```

**Expected Output:** Error (key not found).

4. Verify DynamoDB status updated:

```bash
aws dynamodb get-item \
  --table-name keyguardian-audit-log \
  --key '{"KeyName": {"S": "prod-devops-expired-keypair"}, "Region": {"S": "ap-south-1"}}' \
  --region ap-south-1 \
  --query 'Item.Status.S' \
  --output text
```

**Expected Output:**
```
DELETED
```

5. Verify email notification sent for deletion.

**✅ Test Pass Criteria:**
- Cleanup Lambda identifies expired key
- Key pair deleted from EC2
- Secret deleted from Secrets Manager
- DynamoDB status updated to `DELETED`
- Email notification sent

---

## 4. Security Testing

### 4.1 KMS Encryption Verification

**Objective:** Verify private keys are encrypted with KMS.

**Test Steps:**

1. Retrieve secret metadata:

```bash
aws secretsmanager describe-secret \
  --secret-id keyguardian/ec2/ap-south-1/prod-devops-test-keypair \
  --region ap-south-1 \
  --query 'KmsKeyId' \
  --output text
```

**Expected Output:** KMS key ARN (not `aws/secretsmanager` default key).

```
arn:aws:kms:ap-south-1:123456789012:key/abcd1234-...
```

2. Verify KMS key alias:

```bash
aws kms list-aliases \
  --region ap-south-1 \
  --query "Aliases[?AliasName=='alias/keyguardian'].TargetKeyId" \
  --output text
```

**Expected Output:** Key ID matching the secret's KmsKeyId.

**✅ Test Pass Criteria:**
- Secrets use customer-managed KMS key (not default)
- KMS key alias matches `alias/keyguardian`

---

### 4.2 IAM Least-Privilege Verification

**Objective:** Verify Lambda roles have minimal permissions.

**Test Steps:**

1. Get Lambda execution role:

```bash
aws lambda get-function-configuration \
  --function-name keyguardian-event-handler \
  --region ap-south-1 \
  --query 'Role' \
  --output text
```

2. Retrieve role policies:

```bash
aws iam list-attached-role-policies \
  --role-name keyguardian-event-handler-role \
  --query 'AttachedPolicies[*].PolicyName'
```

3. Check policy permissions (should NOT include):

```bash
aws iam get-policy-version \
  --policy-arn <policy-arn> \
  --version-id v1 \
  --query 'PolicyVersion.Document.Statement[*].Action'
```

**❌ Should NOT Be Present:**
- `iam:*`
- `ec2:DeleteKeyPair` (in event handler role)
- `*:*` (wildcard permissions)
- `secretsmanager:DeleteSecret` (in event handler role)

**✅ Test Pass Criteria:**
- Event handler role does NOT have deletion permissions
- Cleanup handler role has deletion permissions
- No wildcard administrative permissions

---

### 4.3 CloudWatch Logs Privacy Verification

**Objective:** Verify private keys are NOT logged to CloudWatch.

**Test Steps:**

1. Search Lambda logs for private key material:

```bash
aws logs filter-log-events \
  --log-group-name /aws/lambda/keyguardian-event-handler \
  --region ap-south-1 \
  --filter-pattern "BEGIN RSA PRIVATE KEY"
```

**Expected Output:** No results (empty).

2. Search for sensitive keywords:

```bash
aws logs filter-log-events \
  --log-group-name /aws/lambda/keyguardian-event-handler \
  --region ap-south-1 \
  --filter-pattern "keyMaterial"
```

**Expected Output:** Only log messages saying "Stored private key" (no actual key content).

**✅ Test Pass Criteria:**
- No private key material in CloudWatch Logs
- No sensitive data (keyMaterial content) logged

---

### 4.4 Secrets Manager Access Control Test

**Objective:** Verify only Lambda can retrieve secrets.

**Test Steps:**

1. Attempt to retrieve secret using IAM user credentials (not Lambda role):

```bash
aws secretsmanager get-secret-value \
  --secret-id keyguardian/ec2/ap-south-1/prod-devops-test-keypair \
  --region ap-south-1
```

**Expected Outcome:**
- If using admin credentials: Should succeed (admins bypass restrictions)
- If using limited IAM user: Should fail with `AccessDeniedException`

2. Review KMS key policy to confirm Lambda role is allowed:

```bash
aws kms get-key-policy \
  --key-id alias/keyguardian \
  --policy-name default \
  --region ap-south-1 \
  --query 'Policy' \
  --output text | jq '.Statement[] | select(.Sid=="Allow Lambda to decrypt secrets")'
```

**✅ Test Pass Criteria:**
- KMS key policy explicitly allows Lambda execution role
- Non-Lambda users cannot retrieve secrets (unless admin)

---

## 5. Performance Testing

### 5.1 Lambda Execution Time

**Objective:** Measure Lambda cold start and warm execution times.

**Test Steps:**

1. Invoke Lambda multiple times and measure duration:

```bash
for i in {1..5}; do
  aws ec2 create-key-pair --key-name test-perf-$i --region ap-south-1
  sleep 20
  aws logs tail /aws/lambda/keyguardian-event-handler --since 1m --region ap-south-1 | grep "Duration:"
done
```

**Expected Durations:**
- Cold start: 1-3 seconds
- Warm execution: 300-800 ms

2. Check CloudWatch Lambda metrics:

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/Lambda \
  --metric-name Duration \
  --dimensions Name=FunctionName,Value=keyguardian-event-handler \
  --start-time $(date -u -d "1 hour ago" +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 300 \
  --statistics Average,Maximum \
  --region ap-south-1
```

**✅ Test Pass Criteria:**
- Average execution time < 1 second
- Maximum execution time < 5 seconds
- No timeout errors (30-second limit)

---

### 5.2 DynamoDB Write Throughput

**Objective:** Verify DynamoDB can handle burst key creation.

**Test Steps:**

1. Create 10 key pairs rapidly:

```bash
for i in {1..10}; do
  aws ec2 create-key-pair --key-name burst-test-$i --region ap-south-1 &
done
wait
```

2. Wait 30 seconds, then verify all entries in DynamoDB:

```bash
aws dynamodb scan \
  --table-name keyguardian-audit-log \
  --region ap-south-1 \
  --filter-expression "begins_with(KeyName, :prefix)" \
  --expression-attribute-values '{":prefix": {"S": "burst-test-"}}' \
  --query 'Count'
```

**Expected Output:** `10` (all keys logged).

3. Check DynamoDB throttling metrics:

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/DynamoDB \
  --metric-name UserErrors \
  --dimensions Name=TableName,Value=keyguardian-audit-log \
  --start-time $(date -u -d "1 hour ago" +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 300 \
  --statistics Sum \
  --region ap-south-1
```

**✅ Test Pass Criteria:**
- All 10 key pairs logged to DynamoDB
- No throttling errors (`UserErrors = 0`)
- DynamoDB on-demand mode handles burst

---

## 6. Compliance Testing

### 6.1 CIS Benchmark Validation

**Objective:** Verify alignment with CIS AWS Foundations Benchmark.

**Test Steps:**

1. **CIS 2.1.1:** CloudTrail enabled in all regions

```bash
aws cloudtrail describe-trails \
  --region ap-south-1 \
  --query 'trailList[?IsMultiRegionTrail==`true`].[Name]'
```

**Expected Output:** `keyguardian-trail` present.

2. **CIS 2.1.2:** CloudTrail log file validation enabled

```bash
aws cloudtrail get-trail \
  --name keyguardian-trail \
  --region ap-south-1 \
  --query 'Trail.LogFileValidationEnabled'
```

**Expected Output:** `true`.

3. **CIS 3.1:** KMS key rotation enabled

```bash
aws kms get-key-rotation-status \
  --key-id alias/keyguardian \
  --region ap-south-1 \
  --query 'KeyRotationEnabled'
```

**Expected Output:** `true`.

**✅ Test Pass Criteria:**
- Multi-region CloudTrail enabled
- Log file validation enabled
- KMS key rotation enabled

---

## 7. Disaster Recovery Testing

### 7.1 DynamoDB Point-in-Time Recovery

**Objective:** Verify audit logs can be restored.

**Test Steps:**

1. Verify PITR is enabled:

```bash
aws dynamodb describe-continuous-backups \
  --table-name keyguardian-audit-log \
  --region ap-south-1 \
  --query 'ContinuousBackupsDescription.PointInTimeRecoveryDescription.PointInTimeRecoveryStatus'
```

**Expected Output:** `ENABLED`.

2. Simulate accidental deletion (create backup first):

```bash
# Export table to S3 (optional backup)
aws dynamodb export-table-to-point-in-time \
  --table-arn arn:aws:dynamodb:ap-south-1:123456789012:table/keyguardian-audit-log \
  --s3-bucket keyguardian-backup \
  --region ap-south-1
```

**✅ Test Pass Criteria:**
- PITR enabled (35-day retention)
- Export to S3 succeeds

---

### 7.2 Secrets Manager Recovery

**Objective:** Verify deleted secrets can be recovered.

**Test Steps:**

1. Delete a test secret:

```bash
aws secretsmanager delete-secret \
  --secret-id keyguardian/ec2/ap-south-1/test-recovery-keypair \
  --region ap-south-1
```

2. Restore within recovery window:

```bash
aws secretsmanager restore-secret \
  --secret-id keyguardian/ec2/ap-south-1/test-recovery-keypair \
  --region ap-south-1
```

**Expected Output:** Secret restored successfully.

**✅ Test Pass Criteria:**
- Secrets have 30-day recovery window (unless force-deleted)
- Restore operation succeeds

---

## 8. Automated Testing

### 8.1 Python Unit Tests

Create `tests/test_lambda.py`:

```python
import unittest
from lambda.key_event_handler import validate_key_name

class TestKeyValidation(unittest.TestCase):
    def test_valid_key_name(self):
        """Test valid key naming pattern"""
        self.assertTrue(validate_key_name("prod-devops-john-keypair"))
    
    def test_invalid_key_name(self):
        """Test invalid key naming pattern"""
        self.assertFalse(validate_key_name("invalid-key"))
    
    def test_empty_key_name(self):
        """Test empty key name"""
        self.assertFalse(validate_key_name(""))

if __name__ == '__main__':
    unittest.main()
```

Run tests:

```bash
cd lambda
python -m pytest tests/ -v
```

---

## Test Summary Checklist

| Test Category | Test Name | Pass/Fail | Notes |
|---------------|-----------|-----------|-------|
| **Functional** | Key Creation Detection | ⬜ | |
| **Functional** | Validation Failure | ⬜ | |
| **Functional** | Multi-Region Support | ⬜ | |
| **Functional** | Cleanup Handler | ⬜ | |
| **Security** | KMS Encryption | ⬜ | |
| **Security** | IAM Least-Privilege | ⬜ | |
| **Security** | CloudWatch Privacy | ⬜ | |
| **Security** | Secrets Access Control | ⬜ | |
| **Performance** | Lambda Execution Time | ⬜ | |
| **Performance** | DynamoDB Throughput | ⬜ | |
| **Compliance** | CIS Benchmark | ⬜ | |
| **DR** | DynamoDB PITR | ⬜ | |
| **DR** | Secrets Recovery | ⬜ | |

---

## Troubleshooting Common Test Failures

| Failure | Likely Cause | Solution |
|---------|--------------|----------|
| Lambda not triggering | CloudTrail not enabled | Verify `aws cloudtrail get-trail-status` |
| Email not received | Invalid Gmail App Password | Regenerate at myaccount.google.com/apppasswords |
| DynamoDB access denied | IAM role missing permissions | Check Lambda execution role policies |
| Secrets Manager errors | KMS key policy issue | Verify Lambda role in KMS key policy |
| Multi-region test fails | CloudTrail single-region | Ensure `IsMultiRegionTrail = true` |

---

**Last Updated:** November 17, 2025  
**Version:** 1.0.0

---

**KeyGuardian** - Comprehensive Testing for Production-Ready Deployment

