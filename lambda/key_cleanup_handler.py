"""
Lambda function handler for scheduled cleanup of expired EC2 key pairs.
Runs daily via EventBridge cron schedule.
"""
import json
import os
import logging
from typing import Dict, Any, List
import boto3
from botocore.exceptions import ClientError
from utils import is_key_expired, get_all_regions, KEY_EXPIRY_DAYS
from dynamo_logger import get_expired_key_pairs, delete_audit_log_entry, update_key_pair_status
from secrets_writer import delete_private_key_secret
from gmail_notifier import send_key_deletion_alert

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize AWS clients
ec2_client = boto3.client('ec2')
AWS_REGION = os.environ.get('AWS_REGION', 'ap-south-1')


def delete_ec2_key_pair(key_name: str, region: str) -> bool:
    """
    Delete an EC2 key pair.
    
    Args:
        key_name: Name of the key pair
        region: AWS region
    
    Returns:
        True if successful, False otherwise
    """
    try:
        ec2_regional = boto3.client('ec2', region_name=region)
        ec2_regional.delete_key_pair(KeyName=key_name)
        logger.info(f"Successfully deleted EC2 key pair: {key_name} in {region}")
        return True
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'InvalidKeyPair.NotFound':
            logger.info(f"Key pair not found (already deleted): {key_name} in {region}")
            return True  # Already deleted
        else:
            logger.error(f"Failed to delete EC2 key pair {key_name}: {str(e)}")
            return False


def cleanup_expired_key_pair(key_pair_record: Dict[str, Any]) -> bool:
    """
    Clean up a single expired key pair.
    
    Args:
        key_pair_record: DynamoDB record of the key pair
    
    Returns:
        True if successful, False otherwise
    """
    key_name = key_pair_record['KeyName']
    region = key_pair_record['Region']
    
    logger.info(f"Cleaning up expired key pair: {key_name} in {region}")
    
    success = True
    
    # 1. Delete from EC2
    if not delete_ec2_key_pair(key_name, region):
        success = False
    
    # 2. Delete private key from Secrets Manager
    if not delete_private_key_secret(key_name, region):
        success = False
    
    # 3. Delete audit log entry
    if not delete_audit_log_entry(key_name, region):
        success = False
    
    # 4. Send deletion alert
    try:
        send_key_deletion_alert(
            key_name=key_name,
            region=region,
            reason=f"Automated cleanup: Key pair expired after {KEY_EXPIRY_DAYS} days"
        )
    except Exception as e:
        logger.error(f"Failed to send deletion alert: {str(e)}")
        # Don't fail the cleanup if alert fails
    
    return success


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Main Lambda handler for scheduled cleanup.
    
    Args:
        event: EventBridge scheduled event
        context: Lambda context
    
    Returns:
        Response dictionary
    """
    try:
        logger.info("Starting scheduled cleanup of expired key pairs")
        
        # Get all expired key pairs from DynamoDB
        expired_key_pairs = get_expired_key_pairs()
        logger.info(f"Found {len(expired_key_pairs)} expired key pairs")
        
        cleaned_count = 0
        failed_count = 0
        cleaned_keys = []
        failed_keys = []
        
        # Process each expired key pair
        for key_pair_record in expired_key_pairs:
            key_name = key_pair_record['KeyName']
            region = key_pair_record['Region']
            
            try:
                if cleanup_expired_key_pair(key_pair_record):
                    cleaned_count += 1
                    cleaned_keys.append(f"{key_name} ({region})")
                    logger.info(f"Successfully cleaned up: {key_name} in {region}")
                else:
                    failed_count += 1
                    failed_keys.append(f"{key_name} ({region})")
                    logger.warning(f"Failed to clean up: {key_name} in {region}")
            except Exception as e:
                failed_count += 1
                failed_keys.append(f"{key_name} ({region})")
                logger.error(f"Error cleaning up {key_name}: {str(e)}")
        
        # Summary
        summary = {
            'total_expired': len(expired_key_pairs),
            'cleaned': cleaned_count,
            'failed': failed_count,
            'cleaned_keys': cleaned_keys,
            'failed_keys': failed_keys
        }
        
        logger.info(f"Cleanup completed: {json.dumps(summary)}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Cleanup completed',
                'summary': summary
            })
        }
    
    except Exception as e:
        logger.error(f"Error during cleanup: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': 'Cleanup failed',
                'message': str(e)
            })
        }

