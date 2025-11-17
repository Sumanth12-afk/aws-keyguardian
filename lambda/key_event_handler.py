"""
Lambda function handler for EC2 CreateKeyPair events.
Triggered by EventBridge when a key pair is created.
"""
import json
import os
import logging
from typing import Dict, Any
from utils import (
    extract_event_details,
    validate_required_tags,
    get_current_timestamp
)
from secrets_writer import store_private_key
from dynamo_logger import log_key_pair_creation, update_key_pair_status
from gmail_notifier import send_key_creation_alert

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Main Lambda handler for EC2 CreateKeyPair events.
    
    Args:
        event: EventBridge event containing CloudTrail data
        context: Lambda context
    
    Returns:
        Response dictionary
    """
    try:
        logger.info(f"Received event: {json.dumps(event)}")
        
        # Extract event details
        event_details = extract_event_details(event)
        key_name = event_details['key_name']
        region = event_details['region']
        private_key = event_details['private_key']
        
        logger.info(f"Processing key pair creation: {key_name} in {region}")
        
        # Validate key pair naming convention and tags
        is_valid, validation_errors = validate_required_tags(key_name, region)
        validation_status = 'PASSED' if is_valid else 'FAILED'
        
        # Add validation info to metadata
        event_details['validation_status'] = validation_status
        event_details['validation_errors'] = validation_errors
        
        # Store private key in Secrets Manager (only if we have it)
        secret_arn = None
        if private_key:
            try:
                secret_arn = store_private_key(
                    key_name=key_name,
                    region=region,
                    private_key=private_key,
                    metadata=event_details
                )
                logger.info(f"Stored private key in Secrets Manager: {secret_arn}")
            except Exception as e:
                logger.error(f"Failed to store private key: {str(e)}")
                # Continue processing even if secret storage fails
        else:
            logger.warning("No private key material found in event response")
        
        # Log to DynamoDB
        try:
            log_key_pair_creation(
                key_name=key_name,
                region=region,
                metadata=event_details,
                status='ACTIVE' if is_valid else 'VALIDATION_FAILED'
            )
            logger.info(f"Logged key pair to DynamoDB: {key_name}")
        except Exception as e:
            logger.error(f"Failed to log to DynamoDB: {str(e)}")
        
        # Send Gmail alert
        try:
            send_key_creation_alert(
                key_name=key_name,
                region=region,
                metadata=event_details,
                validation_passed=is_valid
            )
            logger.info(f"Sent alert email for key pair: {key_name}")
        except Exception as e:
            logger.error(f"Failed to send alert: {str(e)}")
        
        # Update status if validation failed
        if not is_valid:
            try:
                update_key_pair_status(
                    key_name=key_name,
                    region=region,
                    status='VALIDATION_FAILED',
                    additional_data={'ValidationErrors': validation_errors}
                )
            except Exception as e:
                logger.error(f"Failed to update status: {str(e)}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Key pair processed successfully',
                'key_name': key_name,
                'region': region,
                'validation_status': validation_status,
                'secret_arn': secret_arn
            })
        }
    
    except Exception as e:
        logger.error(f"Error processing key pair creation: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': 'Failed to process key pair creation',
                'message': str(e)
            })
        }

