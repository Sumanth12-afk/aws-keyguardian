"""
Module for logging EC2 key pair metadata to DynamoDB.
"""
import os
import boto3
from typing import Dict, Any
from botocore.exceptions import ClientError
from utils import calculate_ttl, get_current_timestamp

dynamodb = boto3.resource('dynamodb')
TABLE_NAME = os.environ.get('TABLE_NAME', 'keyguardian-audit-log')


def log_key_pair_creation(key_name: str, region: str, metadata: Dict[str, Any], status: str = 'ACTIVE') -> bool:
    """
    Log EC2 key pair creation to DynamoDB audit log.
    
    Args:
        key_name: Name of the EC2 key pair
        region: AWS region where the key pair was created
        metadata: Additional metadata (creator, timestamp, etc.)
        status: Status of the key pair (ACTIVE, EXPIRED, DELETED)
    
    Returns:
        True if successful, False otherwise
    """
    table = dynamodb.Table(TABLE_NAME)
    
    try:
        item = {
            'KeyName': key_name,
            'Region': region,
            'Status': status,
            'CreatorARN': metadata.get('creator_arn', 'unknown'),
            'CreatorType': metadata.get('creator_type', 'unknown'),
            'CreatorPrincipal': metadata.get('creator_principal', 'unknown'),
            'CreatedAt': metadata.get('event_time', get_current_timestamp()),
            'LastUpdated': get_current_timestamp(),
            'TTL': calculate_ttl(),
            'EventID': metadata.get('event_id', 'unknown'),
            'ValidationStatus': metadata.get('validation_status', 'PENDING'),
            'ValidationErrors': metadata.get('validation_errors', [])
        }
        
        table.put_item(Item=item)
        print(f"Successfully logged key pair {key_name} to DynamoDB")
        return True
    
    except ClientError as e:
        print(f"Failed to log to DynamoDB: {str(e)}")
        return False


def update_key_pair_status(key_name: str, region: str, status: str, additional_data: Dict[str, Any] = None) -> bool:
    """
    Update the status of a key pair in DynamoDB.
    
    Args:
        key_name: Name of the EC2 key pair
        region: AWS region
        status: New status
        additional_data: Additional fields to update
    
    Returns:
        True if successful, False otherwise
    """
    table = dynamodb.Table(TABLE_NAME)
    
    try:
        update_expression = "SET #status = :status, LastUpdated = :timestamp"
        expression_attribute_names = {'#status': 'Status'}
        expression_attribute_values = {
            ':status': status,
            ':timestamp': get_current_timestamp()
        }
        
        if additional_data:
            for key, value in additional_data.items():
                update_expression += f", {key} = :{key}"
                expression_attribute_values[f":{key}"] = value
        
        table.update_item(
            Key={
                'KeyName': key_name,
                'Region': region
            },
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_attribute_names,
            ExpressionAttributeValues=expression_attribute_values
        )
        
        print(f"Successfully updated status for {key_name} to {status}")
        return True
    
    except ClientError as e:
        print(f"Failed to update DynamoDB: {str(e)}")
        return False


def get_expired_key_pairs() -> list:
    """
    Scan DynamoDB for key pairs that are expired or near expiry.
    
    Returns:
        List of key pair records
    """
    table = dynamodb.Table(TABLE_NAME)
    expired_keys = []
    
    try:
        # Scan all items (for small datasets, this is acceptable)
        # For larger datasets, consider using GSI with TTL
        response = table.scan(
            FilterExpression='Status = :status',
            ExpressionAttributeValues={':status': 'ACTIVE'}
        )
        
        from utils import is_key_expired
        
        for item in response.get('Items', []):
            created_at = item.get('CreatedAt', '')
            if is_key_expired(created_at):
                expired_keys.append(item)
        
        # Handle pagination
        while 'LastEvaluatedKey' in response:
            response = table.scan(
                FilterExpression='Status = :status',
                ExpressionAttributeValues={':status': 'ACTIVE'},
                ExclusiveStartKey=response['LastEvaluatedKey']
            )
            for item in response.get('Items', []):
                created_at = item.get('CreatedAt', '')
                if is_key_expired(created_at):
                    expired_keys.append(item)
        
        return expired_keys
    
    except ClientError as e:
        print(f"Failed to scan DynamoDB: {str(e)}")
        return []


def delete_audit_log_entry(key_name: str, region: str) -> bool:
    """
    Delete an audit log entry from DynamoDB.
    
    Args:
        key_name: Name of the EC2 key pair
        region: AWS region
    
    Returns:
        True if successful, False otherwise
    """
    table = dynamodb.Table(TABLE_NAME)
    
    try:
        table.delete_item(
            Key={
                'KeyName': key_name,
                'Region': region
            }
        )
        print(f"Successfully deleted audit log entry for {key_name} in {region}")
        return True
    except ClientError as e:
        print(f"Failed to delete audit log entry: {str(e)}")
        return False

