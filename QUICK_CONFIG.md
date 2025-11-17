# Quick Configuration Guide

## 🔐 What You Need to Configure

### 1. In `terraform/terraform.tfvars` (3 REQUIRED values)

```hcl
# REQUIRED - Change these 3 values:
gmail_user      = "your-email@gmail.com"           # Your Gmail address
alert_receiver  = "security-team@example.com"      # Where alerts go
aws_region      = "ap-south-1"                     # Your AWS region
```

### 2. In AWS Secrets Manager (1 REQUIRED secret)

**Secret Name**: `keyguardian/gmail-password`  
**Secret Value**: Your Gmail App Password (16 characters, no spaces)

**Create it with**:
```bash
aws secretsmanager create-secret \
  --name keyguardian/gmail-password \
  --secret-string "your-16-char-app-password" \
  --region ap-south-1
```

---

## ⚠️ Important: What Goes Where

| What | Where | Example |
|------|-------|---------|
| Gmail address | `terraform.tfvars` | `gmail_user = "your-email@gmail.com"` |
| Gmail App Password | **Secrets Manager** | Secret name: `keyguardian/gmail-password` |
| Alert receiver email | `terraform.tfvars` | `alert_receiver = "team@example.com"` |
| AWS region | `terraform.tfvars` | `aws_region = "ap-south-1"` |

---

## ❌ Common Mistake

**WRONG** - Don't put the password in terraform.tfvars:
```hcl
gmail_password_secret_name = "nodg salv mfeb unsw"  # ❌ This is the PASSWORD, not the secret name!
```

**CORRECT** - The secret name should be:
```hcl
gmail_password_secret_name = "keyguardian/gmail-password"  # ✅ This is the secret NAME
```

The actual password goes in Secrets Manager, not in Terraform!

---

## ✅ Step-by-Step

1. **Get Gmail App Password** (see [GMAIL_SETUP.md](GMAIL_SETUP.md))
   - Example: `nodgsalvmfebunsw` (16 chars, no spaces)

2. **Store in Secrets Manager**:
   ```bash
   aws secretsmanager create-secret \
     --name keyguardian/gmail-password \
     --secret-string "" \
     --region ap-south-1
   ```

3. **Configure terraform.tfvars**:
   ```hcl
   gmail_user              = "threadriders@gmail.com"
   gmail_password_secret_name = "keyguardian/gmail-password"  # Secret NAME, not password!
   alert_receiver          = "security-team@example.com"
   aws_region             = "ap-south-1"
   ```

---

## 📋 Checklistaws secretsmanager create-secret \
     --name keyguardian/gmail-password \
     --secret-string "nodgsalvmfebunsw" \
     --region ap-south-1

- [ ] Gmail App Password generated (16 characters)
- [ ] Password stored in Secrets Manager with name `keyguardian/gmail-password`
- [ ] `terraform.tfvars` has correct `gmail_user`
- [ ] `terraform.tfvars` has correct `alert_receiver`
- [ ] `terraform.tfvars` has `gmail_password_secret_name = "keyguardian/gmail-password"` (the NAME, not the password!)
- [ ] `terraform.tfvars` has correct `aws_region`

---

See [CONFIGURATION_GUIDE.md](CONFIGURATION_GUIDE.md) for full details.

