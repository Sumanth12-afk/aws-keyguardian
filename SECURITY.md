# Security Best Practices for KeyGuardian

This document outlines security best practices for deploying and operating the KeyGuardian EC2 Key Pair Lifecycle Management System.

## 🔐 Secret Management

### Gmail App Password Storage

**DO:**
- ✅ Store Gmail app password in AWS Secrets Manager (not in environment variables)
- ✅ Use a dedicated Gmail account with 2FA enabled
- ✅ Generate a unique App Password specifically for KeyGuardian
- ✅ Rotate the App Password periodically (every 90 days recommended)
- ✅ Use KMS encryption for the Secrets Manager secret

**DON'T:**
- ❌ Store passwords in Terraform variables or code
- ❌ Use your primary Gmail account password
- ❌ Commit secrets to version control
- ❌ Share App Passwords across multiple services

### Private Key Storage

**DO:**
- ✅ Store all EC2 private keys in Secrets Manager with KMS encryption
- ✅ Use customer-managed KMS keys (not AWS-managed)
- ✅ Enable KMS key rotation
- ✅ Set appropriate KMS key policies with least privilege
- ✅ Use separate KMS keys per environment (dev/staging/prod)

**DON'T:**
- ❌ Log private keys to CloudWatch Logs
- ❌ Store private keys in DynamoDB
- ❌ Include private keys in Lambda response payloads
- ❌ Share KMS keys across unrelated services

## 🔑 IAM Security

### Least Privilege Principle

**Lambda Event Handler Permissions:**
- ✅ Read-only EC2 permissions (`DescribeKeyPairs`, `DescribeTags`)
- ✅ Write access to specific Secrets Manager secrets only
- ✅ Write access to specific DynamoDB table only
- ✅ KMS decrypt/encrypt for specific key only

**Lambda Cleanup Handler Permissions:**
- ✅ Read-only DynamoDB access (Query, Scan)
- ✅ Delete access to specific Secrets Manager secrets
- ✅ Delete EC2 key pairs
- ✅ KMS decrypt for reading secrets

**DON'T:**
- ❌ Grant `ec2:*` or `secretsmanager:*` permissions
- ❌ Allow Lambda to assume roles in other accounts without restrictions
- ❌ Use wildcard resource ARNs unless necessary

### IAM Role Best Practices

1. **Separate Roles**: Use different IAM roles for event handler and cleanup handler
2. **Resource-Specific ARNs**: Specify exact resource ARNs in policies
3. **Condition Keys**: Use condition keys to restrict access by region, time, etc.
4. **Regular Audits**: Review IAM policies quarterly

## 🛡️ Network Security

### VPC Configuration (Optional)

For enhanced security, consider deploying Lambda functions in a VPC:

```hcl
# In lambda.tf, add VPC configuration
vpc_config {
  subnet_ids         = [var.private_subnet_id]
  security_group_ids = [aws_security_group.lambda.id]
}
```

**Benefits:**
- Isolated network environment
- Private endpoints for AWS services
- Additional network-level controls

**Trade-offs:**
- Increased cold start times
- Additional NAT Gateway costs
- More complex networking setup

## 🔒 Encryption

### Data at Rest

- ✅ **DynamoDB**: Encrypted with KMS (customer-managed key)
- ✅ **Secrets Manager**: Encrypted with KMS (customer-managed key)
- ✅ **Lambda Environment Variables**: Encrypted by default (AWS-managed)
- ✅ **CloudWatch Logs**: Encrypted at rest (AWS-managed)

### Data in Transit

- ✅ **HTTPS/TLS**: All AWS API calls use TLS 1.2+
- ✅ **SMTP**: Gmail SMTP uses STARTTLS
- ✅ **Secrets Manager**: All API calls encrypted with TLS

## 📊 Audit and Logging

### CloudWatch Logs

**DO:**
- ✅ Enable CloudWatch Logs for all Lambda functions
- ✅ Set appropriate log retention (30-90 days)
- ✅ Monitor for errors and anomalies
- ✅ Use log encryption

**DON'T:**
- ❌ Log private keys or sensitive data
- ❌ Log full event payloads containing key material
- ❌ Disable logging for production

### DynamoDB Audit Log

**DO:**
- ✅ Enable Point-in-Time Recovery (PITR)
- ✅ Use TTL for automatic cleanup of old records
- ✅ Monitor table metrics for anomalies
- ✅ Regularly review audit logs

### CloudTrail

**DO:**
- ✅ Ensure CloudTrail is enabled and logging to S3
- ✅ Enable CloudTrail log file validation
- ✅ Enable S3 bucket encryption for CloudTrail logs
- ✅ Monitor CloudTrail for unauthorized API calls

## 🚨 Alerting and Monitoring

### Gmail Alerts

**DO:**
- ✅ Send alerts to a dedicated security team email
- ✅ Use a separate Gmail account for sending (not personal)
- ✅ Monitor for failed alert deliveries
- ✅ Set up email forwarding rules for critical alerts

**DON'T:**
- ❌ Send alerts to personal email addresses
- ❌ Include sensitive data in alert emails
- ❌ Disable alerts in production

### CloudWatch Alarms

Set up alarms for:
- Lambda function errors
- Lambda function throttles
- DynamoDB throttling
- Secrets Manager API failures
- KMS key usage anomalies

## 🔄 Key Rotation

### Gmail App Password Rotation

Rotate every 90 days:

1. Generate new App Password in Google Account
2. Update secret in Secrets Manager:
   ```bash
   aws secretsmanager update-secret \
     --secret-id keyguardian/gmail-password \
     --secret-string "new-app-password"
   ```
3. Verify alerts still work
4. Delete old App Password from Google Account

### KMS Key Rotation

- ✅ Enable automatic KMS key rotation (already configured)
- ✅ Monitor key rotation events
- ✅ Test key rotation in non-production first

### EC2 Key Pair Rotation

KeyGuardian automatically deletes expired keys (>90 days). For manual rotation:

1. Create new key pair with proper naming
2. Update EC2 instances to use new key
3. Delete old key pair (will be cleaned up automatically)

## 🧪 Security Testing

### Penetration Testing

Before production deployment:

1. **IAM Policy Testing**: Verify least privilege with AWS IAM Policy Simulator
2. **Secret Access**: Attempt to access secrets without proper permissions
3. **Lambda Injection**: Test for code injection vulnerabilities
4. **Event Spoofing**: Verify EventBridge events are properly validated

### Compliance

KeyGuardian helps with:
- ✅ **SOC 2**: Automated audit logging
- ✅ **PCI DSS**: Secure key storage and rotation
- ✅ **HIPAA**: Encryption of sensitive data
- ✅ **GDPR**: Automated data lifecycle management

## 🚫 Security Anti-Patterns to Avoid

1. **Hardcoded Secrets**: Never hardcode passwords or API keys
2. **Overly Permissive IAM**: Avoid wildcard permissions
3. **Disabled Logging**: Always enable CloudWatch Logs
4. **Public Secrets**: Never make Secrets Manager secrets publicly accessible
5. **Shared Accounts**: Use separate AWS accounts for dev/staging/prod
6. **No Monitoring**: Always set up CloudWatch alarms
7. **Weak Naming**: Enforce strict naming conventions
8. **No Cleanup**: Ensure TTL and cleanup jobs are working

## 🔍 Incident Response

### If a Key Pair is Compromised

1. **Immediate Actions**:
   - Delete the key pair from EC2
   - Delete the secret from Secrets Manager
   - Revoke access in IAM if applicable
   - Review CloudTrail logs for unauthorized access

2. **Investigation**:
   - Check DynamoDB audit log for key creation details
   - Review CloudWatch Logs for anomalies
   - Analyze CloudTrail for suspicious API calls

3. **Remediation**:
   - Rotate all affected key pairs
   - Update IAM policies if needed
   - Review and update security controls

### If Gmail Account is Compromised

1. Immediately revoke the App Password
2. Generate a new App Password
3. Update the secret in Secrets Manager
4. Review sent emails for any unauthorized alerts

## 📋 Security Checklist

Before deploying to production:

- [ ] Gmail App Password stored in Secrets Manager
- [ ] KMS key created and configured
- [ ] IAM roles follow least privilege
- [ ] CloudWatch Logs enabled with encryption
- [ ] DynamoDB encryption enabled
- [ ] CloudTrail enabled and logging
- [ ] Alert email address configured
- [ ] Key naming pattern validated
- [ ] Cleanup schedule configured
- [ ] CloudWatch alarms configured
- [ ] Backup and recovery procedures documented
- [ ] Security team notified of deployment

## 🔐 Additional Security Recommendations

1. **Multi-Account Strategy**: Deploy KeyGuardian in a dedicated security account
2. **Cross-Account Access**: Use IAM roles for cross-account key management
3. **Secrets Manager Replication**: Enable replication for disaster recovery
4. **AWS Organizations**: Use SCPs to enforce key pair naming conventions
5. **Automated Compliance**: Integrate with AWS Config for compliance checks
6. **SIEM Integration**: Forward CloudWatch Logs to SIEM for analysis

## 📚 References

- [AWS Secrets Manager Best Practices](https://docs.aws.amazon.com/secretsmanager/latest/userguide/best-practices.html)
- [AWS KMS Security Best Practices](https://docs.aws.amazon.com/kms/latest/developerguide/best-practices.html)
- [AWS Lambda Security Best Practices](https://docs.aws.amazon.com/lambda/latest/dg/security-best-practices.html)
- [AWS IAM Best Practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html)

---

**Remember**: Security is an ongoing process. Regularly review and update your security controls.

