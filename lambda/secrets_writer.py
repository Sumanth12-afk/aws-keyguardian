"""
Module for securely storing EC2 key pair private keys in AWS Secrets Manager.
"""
import os
import boto3
from typing import Dict, Any
from botocore.exceptions import ClientError
from utils import get_kms_key_id

secrets_client = boto3.client('secretsmanager')
SECRETS_PREFIX = os.environ.get('SECRETS_PREFIX', 'keyguardian/ec2/')


def store_private_key(key_name: str, region: str, private_key: str, metadata: Dict[str, Any]) -> str:
    """
    Store EC2 key pair private key in Secrets Manager with KMS encryption.
    
    Args:
        key_name: Name of the EC2 key pair
        region: AWS region where the key pair was created
        private_key: The private key material
        metadata: Additional metadata to store as tags
    
    Returns:
        ARN of the created secret
    """
    secret_name = f"{SECRETS_PREFIX}{region}/{key_name}"
    kms_key_id = get_kms_key_id()
    
    try:
        # Create secret with private key
        response = secrets_client.create_secret(
            Name=secret_name,
            Description=f"EC2 Key Pair private key for {key_name} in {region}",
            SecretString=private_key,
            KmsKeyId=kms_key_id,
            Tags=[
                {'Key': 'KeyName', 'Value': key_name},
                {'Key': 'Region', 'Value': region},
                {'Key': 'CreatedBy', 'Value': metadata.get('creator_arn', 'unknown')},
                {'Key': 'Project', 'Value': 'KeyGuardian'},
                {'Key': 'ManagedBy', 'Value': 'Terraform'}
            ]
        )
        
        print(f"Successfully stored private key for {key_name} in Secrets Manager: {response['ARN']}")
        return response['ARN']
    
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'ResourceExistsException':
            # Secret already exists, update it
            print(f"Secret already exists, updating: {secret_name}")
            response = secrets_client.update_secret(
                SecretId=secret_name,
                SecretString=private_key,
                KmsKeyId=kms_key_id
            )
            return response['ARN']
        else:
            raise Exception(f"Failed to store private key in Secrets Manager: {str(e)}")


def delete_private_key_secret(key_name: str, region: str) -> bool:
    """
    Delete the private key secret from Secrets Manager.
    
    Args:
        key_name: Name of the EC2 key pair
        region: AWS region where the key pair exists
    
    Returns:
        True if successful, False otherwise
    """
    secret_name = f"{SECRETS_PREFIX}{region}/{key_name}"
    
    try:
        secrets_client.delete_secret(
            SecretId=secret_name,
            ForceDeleteWithoutRecovery=True
        )
        print(f"Successfully deleted secret: {secret_name}")
        return True
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'ResourceNotFoundException':
            print(f"Secret not found: {secret_name}")
            return True  # Already deleted
        else:
            print(f"Failed to delete secret {secret_name}: {str(e)}")
            return False

