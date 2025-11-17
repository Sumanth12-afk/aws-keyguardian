# Gmail Setup Guide for KeyGuardian

This guide walks you through setting up Gmail credentials for KeyGuardian's email alert system.

## 📧 Why Gmail App Passwords?

KeyGuardian uses Gmail SMTP to send security alerts. For security reasons, Google requires:
- **2-Step Verification** to be enabled
- **App Passwords** (not your regular Gmail password) for third-party applications

## 🔐 Step-by-Step Setup

### Step 1: Enable 2-Step Verification

1. Go to your [Google Account Security page](https://myaccount.google.com/security)
2. Sign in with your Gmail account
3. Under **"Signing in to Google"**, find **"2-Step Verification"**
4. Click **"Get started"** or **"2-Step Verification"** (if already enabled, skip to Step 2)
5. Follow the prompts to:
   - Verify your phone number
   - Choose verification method (text message, authenticator app, etc.)
   - Complete the setup

**Note**: If 2-Step Verification is already enabled, you'll see "On" with a toggle switch.

### Step 2: Generate App Password

1. Still on the [Google Account Security page](https://myaccount.google.com/security)
2. Under **"2-Step Verification"**, click **"App passwords"**
   - If you don't see "App passwords", make sure 2-Step Verification is enabled first
3. You may be asked to sign in again
4. On the App passwords page:
   - **App**: Select **"Mail"**
   - **Device**: Select **"Other (Custom name)"**
   - **Name**: Enter **"KeyGuardian"** (or any name you prefer)
5. Click **"Generate"**
6. **IMPORTANT**: Google will display a **16-character password** (with spaces, like: `abcd efgh ijkl mnop`)
   - **Copy this password immediately** - you won't be able to see it again!
   - Remove the spaces when using it (it should be: `abcdefghijklmnop`)

### Step 3: Store App Password in AWS Secrets Manager

**Before deploying Terraform**, store the App Password in AWS Secrets Manager:

```bash
# Set your AWS region
export AWS_REGION=ap-south-1

# Store the App Password (replace with your actual 16-character password)
aws secretsmanager create-secret \
  --name keyguardian/gmail-password \
  --description "Gmail app-specific password for KeyGuardian alerts" \
  --secret-string "abcdefghijklmnop" \
  --region $AWS_REGION
```

**Note**: Remove spaces from the password Google gives you.

### Step 4: Configure Terraform Variables

In your `terraform/terraform.tfvars` file, set:

```hcl
gmail_user              = "your-email@gmail.com"
alert_receiver          = "security-team@example.com"
gmail_password_secret_name = "keyguardian/gmail-password"
```

**Important**: 
- `gmail_user` is your Gmail address (the one you used to generate the App Password)
- `alert_receiver` is where alerts will be sent (can be the same or different email)
- The App Password itself is stored in Secrets Manager, NOT in Terraform

## 🔍 Verification

### Test Gmail Credentials (Optional)

You can test your Gmail credentials before deploying:

```python
import smtplib
from email.mime.text import MIMEText

# Your credentials
GMAIL_USER = "your-email@gmail.com"
GMAIL_PASSWORD = "your-16-character-app-password"  # No spaces

# Create message
msg = MIMEText("Test email from KeyGuardian")
msg['From'] = GMAIL_USER
msg['To'] = "recipient@example.com"
msg['Subject'] = "KeyGuardian Test"

# Send email
try:
    server = smtplib.SMTP('smtp.gmail.com', 587)
    server.starttls()
    server.login(GMAIL_USER, GMAIL_PASSWORD)
    server.send_message(msg)
    server.quit()
    print("✅ Email sent successfully!")
except Exception as e:
    print(f"❌ Error: {e}")
```

### Verify Secret in AWS

After storing the secret, verify it exists:

```bash
aws secretsmanager describe-secret \
  --secret-id keyguardian/gmail-password \
  --region ap-south-1
```

**Note**: You cannot retrieve the secret value via CLI for security reasons, but you can verify it exists.

## 🔄 Updating Gmail Password

If you need to update the App Password:

### Option 1: Update Existing Secret

```bash
aws secretsmanager update-secret \
  --secret-id keyguardian/gmail-password \
  --secret-string "new-16-character-app-password" \
  --region ap-south-1
```

### Option 2: Generate New App Password

1. Go to [App passwords](https://myaccount.google.com/apppasswords)
2. Find the "KeyGuardian" entry
3. Click the delete/trash icon to revoke the old password
4. Generate a new one following Step 2 above
5. Update the secret in AWS using Option 1

## ⚠️ Troubleshooting

### "App passwords" option not visible

**Problem**: You don't see "App passwords" in your Google Account settings.

**Solution**: 
- Make sure 2-Step Verification is enabled first
- Try refreshing the page
- Use a different browser
- Check if you're using a Google Workspace account (may have different settings)

### "Less secure app access" error

**Problem**: Gmail blocks the connection.

**Solution**: 
- Make sure you're using an **App Password**, not your regular Gmail password
- Verify 2-Step Verification is enabled
- Check that you removed spaces from the App Password

### "Invalid credentials" error

**Problem**: Lambda function can't authenticate with Gmail.

**Solutions**:
1. **Verify the secret exists**:
   ```bash
   aws secretsmanager get-secret-value --secret-id keyguardian/gmail-password
   ```

2. **Check Lambda environment variables**:
   ```bash
   aws lambda get-function-configuration \
     --function-name keyguardian-event-handler \
     --query 'Environment.Variables'
   ```

3. **Check CloudWatch Logs** for detailed error messages:
   ```bash
   aws logs tail /aws/lambda/keyguardian-event-handler --follow
   ```

4. **Verify App Password format**: Should be exactly 16 characters, no spaces

### Gmail blocks the connection

**Problem**: Gmail shows "Sign-in attempt blocked" or similar.

**Solutions**:
- Check your Gmail account for security alerts
- Verify the App Password is correct
- Make sure you're using `smtp.gmail.com` on port `587` with STARTTLS
- Check if your organization has restrictions on SMTP access

## 🔒 Security Best Practices

1. **Never commit App Passwords to Git**: Always store in AWS Secrets Manager
2. **Use dedicated Gmail account**: Consider creating a separate Gmail account for KeyGuardian
3. **Rotate regularly**: Change App Passwords every 90 days
4. **Monitor usage**: Check Gmail account activity for suspicious access
5. **Use least privilege**: The App Password only needs Mail access, nothing else

## 📝 Quick Reference

| Item | Value |
|------|-------|
| SMTP Server | `smtp.gmail.com` |
| SMTP Port | `587` (TLS) |
| Security | STARTTLS |
| Authentication | App Password (16 characters) |
| Username | Your Gmail address |

## 🆘 Need Help?

- [Google Account Help - App Passwords](https://support.google.com/accounts/answer/185833)
- [Google Account Security](https://myaccount.google.com/security)
- Check CloudWatch Logs for detailed error messages
- Review [SECURITY.md](SECURITY.md) for security best practices

---

**Remember**: The App Password is different from your regular Gmail password. Always use the App Password for KeyGuardian!

