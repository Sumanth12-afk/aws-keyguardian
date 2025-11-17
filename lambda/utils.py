"""
Utility functions for KeyGuardian Lambda functions.
"""
import os
import re
import json
import boto3
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional, List, Tuple
from botocore.exceptions import ClientError

# Initialize AWS clients
secrets_client = boto3.client('secretsmanager')
kms_client = boto3.client('kms')
ec2_client = boto3.client('ec2')

# Environment variables
# AWS_REGION is automatically provided by Lambda
AWS_REGION = os.environ.get('AWS_DEFAULT_REGION', boto3.Session().region_name or 'ap-south-1')
KMS_KEY_ALIAS = os.environ.get('KMS_KEY_ALIAS', 'alias/keyguardian')
GMAIL_PASSWORD_SECRET = os.environ.get('GMAIL_PASSWORD_SECRET', 'keyguardian/gmail-password')
KEY_EXPIRY_DAYS = int(os.environ.get('KEY_EXPIRY_DAYS', '90'))
KEY_NAMING_PATTERN = os.environ.get('KEY_NAMING_PATTERN', '^[a-z]+-[a-z]+-[a-z]+-keypair$')
REQUIRED_TAGS = os.environ.get('REQUIRED_TAGS', 'Environment,Team,Owner').split(',')


def get_kms_key_id() -> str:
    """Get KMS key ID from alias."""
    try:
        response = kms_client.describe_key(KeyId=KMS_KEY_ALIAS)
        return response['KeyMetadata']['KeyId']
    except ClientError as e:
        raise Exception(f"Failed to get KMS key: {str(e)}")


def get_gmail_password() -> str:
    """Retrieve Gmail app password from Secrets Manager."""
    try:
        response = secrets_client.get_secret_value(SecretId=GMAIL_PASSWORD_SECRET)
        return response['SecretString']
    except ClientError as e:
        raise Exception(f"Failed to retrieve Gmail password: {str(e)}")


def validate_key_naming(key_name: str) -> bool:
    """Validate key pair naming convention."""
    pattern = re.compile(KEY_NAMING_PATTERN)
    return bool(pattern.match(key_name))


def get_key_pair_tags(key_name: str, region: str) -> Dict[str, str]:
    """Get tags for an EC2 key pair."""
    try:
        ec2_regional = boto3.client('ec2', region_name=region)
        response = ec2_regional.describe_key_pairs(KeyNames=[key_name])
        
        if not response.get('KeyPairs'):
            return {}
        
        key_pair = response['KeyPairs'][0]
        tags = {}
        
        # Key pairs don't have tags directly, but we can check if they exist
        # For now, return empty dict - tags validation will be handled differently
        return tags
    except ClientError as e:
        print(f"Warning: Could not retrieve tags for {key_name}: {str(e)}")
        return {}


def validate_required_tags(key_name: str, region: str) -> Tuple[bool, List[str]]:
    """
    Validate that key pair has required tags.
    Note: EC2 key pairs don't support tags directly, so we'll validate naming convention instead.
    Returns (is_valid, missing_tags).
    """
    # Since EC2 key pairs don't support tags, we validate naming convention
    # which should contain env-team-user-keypair format
    if not validate_key_naming(key_name):
        return False, ["Naming convention validation failed"]
    
    # Extract components from key name (env-team-user-keypair)
    parts = key_name.replace('-keypair', '').split('-')
    if len(parts) < 3:
        return False, ["Key name must follow pattern: <env>-<team>-<user>-keypair"]
    
    return True, []


def calculate_ttl(days: int = KEY_EXPIRY_DAYS) -> int:
    """Calculate TTL timestamp for DynamoDB (Unix epoch time)."""
    expiry_date = datetime.now(timezone.utc) + timedelta(days=days)
    return int(expiry_date.timestamp())


def get_current_timestamp() -> str:
    """Get current timestamp in ISO format."""
    return datetime.now(timezone.utc).isoformat()


def extract_event_details(event: Dict[str, Any]) -> Dict[str, Any]:
    """Extract relevant details from CloudTrail event."""
    try:
        detail = event.get('detail', {})
        request_params = detail.get('requestParameters', {})
        response_elements = detail.get('responseElements', {})
        user_identity = detail.get('userIdentity', {})
        
        key_name = request_params.get('keyName', 'unknown')
        region = detail.get('awsRegion', AWS_REGION)
        
        # Extract private key material from response
        private_key = response_elements.get('keyMaterial', '')
        
        # Extract creator information
        creator_arn = user_identity.get('arn', 'unknown')
        creator_type = user_identity.get('type', 'unknown')
        creator_principal = user_identity.get('principalId', 'unknown')
        
        # Extract event time
        event_time = detail.get('eventTime', get_current_timestamp())
        
        return {
            'key_name': key_name,
            'region': region,
            'private_key': private_key,
            'creator_arn': creator_arn,
            'creator_type': creator_type,
            'creator_principal': creator_principal,
            'event_time': event_time,
            'event_id': detail.get('eventID', 'unknown')
        }
    except Exception as e:
        raise Exception(f"Failed to extract event details: {str(e)}")


def get_all_regions() -> List[str]:
    """Get list of all AWS regions."""
    try:
        ec2 = boto3.client('ec2', region_name='us-east-1')
        response = ec2.describe_regions()
        return [region['RegionName'] for region in response['Regions']]
    except ClientError as e:
        print(f"Warning: Could not retrieve regions, using default: {str(e)}")
        return [AWS_REGION]


def is_key_expired(created_timestamp: str, expiry_days: int = KEY_EXPIRY_DAYS) -> bool:
    """Check if a key pair is expired based on creation timestamp."""
    try:
        created_date = datetime.fromisoformat(created_timestamp.replace('Z', '+00:00'))
        expiry_date = created_date + timedelta(days=expiry_days)
        return datetime.now(timezone.utc) > expiry_date
    except Exception as e:
        print(f"Error checking expiry: {str(e)}")
        return False

