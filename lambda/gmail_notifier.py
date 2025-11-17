"""
Module for sending Gmail alerts via SMTP.
"""
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, Any, Optional
from utils import get_gmail_password

GMAIL_USER = os.environ.get('GMAIL_USER', '')
ALERT_RECEIVER = os.environ.get('ALERT_RECEIVER', '')
GMAIL_SMTP_SERVER = 'smtp.gmail.com'
GMAIL_SMTP_PORT = 587


def send_alert(subject: str, body: str, html_body: Optional[str] = None) -> bool:
    """
    Send email alert via Gmail SMTP.
    
    Args:
        subject: Email subject
        body: Plain text email body
        html_body: Optional HTML email body
    
    Returns:
        True if successful, False otherwise
    """
    if not GMAIL_USER or not ALERT_RECEIVER:
        print("Warning: Gmail credentials not configured, skipping alert")
        return False
    
    try:
        password = get_gmail_password()
        
        # Create message
        msg = MIMEMultipart('alternative')
        msg['From'] = GMAIL_USER
        msg['To'] = ALERT_RECEIVER
        msg['Subject'] = subject
        
        # Add plain text part
        text_part = MIMEText(body, 'plain')
        msg.attach(text_part)
        
        # Add HTML part if provided
        if html_body:
            html_part = MIMEText(html_body, 'html')
            msg.attach(html_part)
        
        # Send email
        with smtplib.SMTP(GMAIL_SMTP_SERVER, GMAIL_SMTP_PORT) as server:
            server.starttls()
            server.login(GMAIL_USER, password)
            server.send_message(msg)
        
        print(f"Successfully sent alert email to {ALERT_RECEIVER}")
        return True
    
    except Exception as e:
        print(f"Failed to send Gmail alert: {str(e)}")
        return False


def send_key_creation_alert(key_name: str, region: str, metadata: Dict[str, Any], validation_passed: bool) -> bool:
    """
    Send alert when a new EC2 key pair is created.
    
    Args:
        key_name: Name of the EC2 key pair
        region: AWS region
        metadata: Key pair metadata
        validation_passed: Whether validation passed
    
    Returns:
        True if successful, False otherwise
    """
    status = "✅ VALIDATED" if validation_passed else "⚠️ VALIDATION FAILED"
    
    subject = f"[KeyGuardian] EC2 Key Pair Created: {key_name} - {status}"
    
    body = f"""
KeyGuardian Alert: EC2 Key Pair Created

Key Pair Details:
-----------------
Key Name: {key_name}
Region: {region}
Status: {status}
Created At: {metadata.get('event_time', 'unknown')}
Creator: {metadata.get('creator_arn', 'unknown')}
Creator Type: {metadata.get('creator_type', 'unknown')}

Validation:
-----------
Validation Status: {'PASSED' if validation_passed else 'FAILED'}
Validation Errors: {', '.join(metadata.get('validation_errors', [])) if not validation_passed else 'None'}

Action Required:
---------------
{'No action required. Key pair has been securely stored.' if validation_passed else 'Please review the key pair and ensure it meets naming conventions and security requirements.'}

This is an automated message from KeyGuardian.
"""
    
    html_body = f"""
    <html>
      <body>
        <h2>KeyGuardian Alert: EC2 Key Pair Created</h2>
        <h3>Key Pair Details</h3>
        <table border="1" cellpadding="5">
          <tr><td><strong>Key Name</strong></td><td>{key_name}</td></tr>
          <tr><td><strong>Region</strong></td><td>{region}</td></tr>
          <tr><td><strong>Status</strong></td><td>{status}</td></tr>
          <tr><td><strong>Created At</strong></td><td>{metadata.get('event_time', 'unknown')}</td></tr>
          <tr><td><strong>Creator</strong></td><td>{metadata.get('creator_arn', 'unknown')}</td></tr>
          <tr><td><strong>Creator Type</strong></td><td>{metadata.get('creator_type', 'unknown')}</td></tr>
        </table>
        <h3>Validation</h3>
        <p><strong>Validation Status:</strong> {'<span style="color: green;">PASSED</span>' if validation_passed else '<span style="color: red;">FAILED</span>'}</p>
        <p><strong>Validation Errors:</strong> {', '.join(metadata.get('validation_errors', [])) if not validation_passed else 'None'}</p>
        <h3>Action Required</h3>
        <p>{'No action required. Key pair has been securely stored.' if validation_passed else 'Please review the key pair and ensure it meets naming conventions and security requirements.'}</p>
        <hr>
        <p><em>This is an automated message from KeyGuardian.</em></p>
      </body>
    </html>
    """
    
    return send_alert(subject, body, html_body)


def send_key_expiry_alert(key_name: str, region: str, days_until_expiry: int) -> bool:
    """
    Send alert when a key pair is nearing expiry.
    
    Args:
        key_name: Name of the EC2 key pair
        region: AWS region
        days_until_expiry: Days until the key expires
    
    Returns:
        True if successful, False otherwise
    """
    subject = f"[KeyGuardian] EC2 Key Pair Expiring Soon: {key_name}"
    
    body = f"""
KeyGuardian Alert: EC2 Key Pair Expiring Soon

Key Pair Details:
-----------------
Key Name: {key_name}
Region: {region}
Days Until Expiry: {days_until_expiry}

Action Required:
---------------
This key pair will be automatically deleted in {days_until_expiry} days.
Please rotate the key pair if it's still in use.

This is an automated message from KeyGuardian.
"""
    
    html_body = f"""
    <html>
      <body>
        <h2>KeyGuardian Alert: EC2 Key Pair Expiring Soon</h2>
        <h3>Key Pair Details</h3>
        <table border="1" cellpadding="5">
          <tr><td><strong>Key Name</strong></td><td>{key_name}</td></tr>
          <tr><td><strong>Region</strong></td><td>{region}</td></tr>
          <tr><td><strong>Days Until Expiry</strong></td><td>{days_until_expiry}</td></tr>
        </table>
        <h3>Action Required</h3>
        <p>This key pair will be automatically deleted in <strong>{days_until_expiry}</strong> days.</p>
        <p>Please rotate the key pair if it's still in use.</p>
        <hr>
        <p><em>This is an automated message from KeyGuardian.</em></p>
      </body>
    </html>
    """
    
    return send_alert(subject, body, html_body)


def send_key_deletion_alert(key_name: str, region: str, reason: str) -> bool:
    """
    Send alert when a key pair is deleted.
    
    Args:
        key_name: Name of the EC2 key pair
        region: AWS region
        reason: Reason for deletion
    
    Returns:
        True if successful, False otherwise
    """
    subject = f"[KeyGuardian] EC2 Key Pair Deleted: {key_name}"
    
    body = f"""
KeyGuardian Alert: EC2 Key Pair Deleted

Key Pair Details:
-----------------
Key Name: {key_name}
Region: {region}
Reason: {reason}

Action Taken:
------------
The key pair and its associated private key have been permanently deleted from:
- EC2 Key Pairs
- AWS Secrets Manager
- DynamoDB Audit Log

This is an automated message from KeyGuardian.
"""
    
    html_body = f"""
    <html>
      <body>
        <h2>KeyGuardian Alert: EC2 Key Pair Deleted</h2>
        <h3>Key Pair Details</h3>
        <table border="1" cellpadding="5">
          <tr><td><strong>Key Name</strong></td><td>{key_name}</td></tr>
          <tr><td><strong>Region</strong></td><td>{region}</td></tr>
          <tr><td><strong>Reason</strong></td><td>{reason}</td></tr>
        </table>
        <h3>Action Taken</h3>
        <p>The key pair and its associated private key have been permanently deleted from:</p>
        <ul>
          <li>EC2 Key Pairs</li>
          <li>AWS Secrets Manager</li>
          <li>DynamoDB Audit Log</li>
        </ul>
        <hr>
        <p><em>This is an automated message from KeyGuardian.</em></p>
      </body>
    </html>
    """
    
    return send_alert(subject, body, html_body)

