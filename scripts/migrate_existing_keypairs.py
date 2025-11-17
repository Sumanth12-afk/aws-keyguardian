"""
Migration script to import existing EC2 key pairs into KeyGuardian DynamoDB.

This script:
1. Discovers all EC2 key pairs across all regions
2. Checks their age (creation date if available, or assumes old)
3. Adds them to DynamoDB audit log
4. Optionally stores private keys in Secrets Manager (if available)

Usage:
    python migrate_existing_keypairs.py --region ap-south-1
    python migrate_existing_keypairs.py --all-regions
    python migrate_existing_keypairs.py --all-regions --dry-run
"""

import argparse
import boto3
import json
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional
from botocore.exceptions import ClientError
import sys

# Configuration
TABLE_NAME = "keyguardian-audit-log"
SECRETS_PREFIX = "keyguardian/ec2/"
KEY_EXPIRY_DAYS = 90


def get_all_regions() -> List[str]:
    """Get list of all AWS regions."""
    try:
        ec2 = boto3.client('ec2', region_name='us-east-1')
        response = ec2.describe_regions()
        return [region['RegionName'] for region in response['Regions']]
    except Exception as e:
        print(f"Error getting regions: {e}")
        return []


def get_key_pairs_in_region(region: str) -> List[Dict[str, Any]]:
    """Get all EC2 key pairs in a region."""
    try:
        ec2 = boto3.client('ec2', region_name=region)
        response = ec2.describe_key_pairs()
        return response.get('KeyPairs', [])
    except ClientError as e:
        print(f"Error getting key pairs in {region}: {e}")
        return []


def estimate_key_age(key_pair: Dict[str, Any]) -> Optional[datetime]:
    """
    Estimate key pair age.
    Note: EC2 doesn't store creation date for key pairs,
    so we'll use a conservative approach.
    """
    # If key pair was created via API, we might have tags or other metadata
    # For now, we'll assume keys without metadata are old (created before KeyGuardian)
    # You can modify this logic based on your needs
    
    # Check if there are any tags that might indicate creation date
    tags = key_pair.get('Tags', [])
    for tag in tags:
        if tag.get('Key') == 'CreatedDate' or tag.get('Key') == 'CreationDate':
            try:
                return datetime.fromisoformat(tag['Value'].replace('Z', '+00:00'))
            except:
                pass
    
    # If no creation date found, assume it's old (created before KeyGuardian)
    # Return None to indicate we don't know, and it should be treated as potentially expired
    return None


def calculate_ttl(days: int = KEY_EXPIRY_DAYS, created_date: Optional[datetime] = None) -> int:
    """Calculate TTL timestamp for DynamoDB."""
    if created_date:
        expiry_date = created_date + timedelta(days=days)
    else:
        # If we don't know creation date, set TTL to now + expiry_days
        # This means it will be cleaned up in 90 days from now
        expiry_date = datetime.now(timezone.utc) + timedelta(days=days)
    return int(expiry_date.timestamp())


def add_to_dynamodb(key_name: str, region: str, created_date: Optional[datetime] = None, dry_run: bool = False, table_name: str = TABLE_NAME, expiry_days: int = KEY_EXPIRY_DAYS) -> bool:
    """Add key pair to DynamoDB audit log."""
    # DynamoDB table is in ap-south-1 (where KeyGuardian is deployed)
    dynamodb = boto3.resource('dynamodb', region_name='ap-south-1')
    table = dynamodb.Table(table_name)
    
    # Determine status
    if created_date:
        age_days = (datetime.now(timezone.utc) - created_date).days
        status = 'EXPIRED' if age_days > expiry_days else 'ACTIVE'
    else:
        # Unknown age - mark as ACTIVE but will be checked during cleanup
        status = 'ACTIVE'
    
    item = {
        'KeyName': key_name,
        'Region': region,
        'Status': status,
        'CreatorARN': 'migration-script',
        'CreatorType': 'Migration',
        'CreatorPrincipal': 'migration-script',
        'CreatedAt': created_date.isoformat() if created_date else datetime.now(timezone.utc).isoformat(),
        'LastUpdated': datetime.now(timezone.utc).isoformat(),
        'TTL': calculate_ttl(expiry_days, created_date),
        'EventID': 'migration-import',
        'ValidationStatus': 'MIGRATED',
        'ValidationErrors': [],
        'MigrationNote': 'Imported by migration script'
    }
    
    if dry_run:
        print(f"[DRY RUN] Would add to DynamoDB: {json.dumps(item, indent=2, default=str)}")
        return True
    
    try:
        table.put_item(Item=item)
        print(f"✅ Added {key_name} ({region}) to DynamoDB - Status: {status}")
        return True
    except ClientError as e:
        print(f"❌ Failed to add {key_name} ({region}) to DynamoDB: {e}")
        return False


def check_secret_exists(key_name: str, region: str) -> bool:
    """Check if secret already exists in Secrets Manager."""
    # Secrets are stored in ap-south-1 (where KeyGuardian is deployed)
    secrets_client = boto3.client('secretsmanager', region_name='ap-south-1')
    secret_name = f"{SECRETS_PREFIX}{region}/{key_name}"
    
    try:
        secrets_client.describe_secret(SecretId=secret_name)
        return True
    except ClientError as e:
        if e.response['Error']['Code'] == 'ResourceNotFoundException':
            return False
        raise


def migrate_region(region: str, dry_run: bool = False, table_name: str = TABLE_NAME, expiry_days: int = KEY_EXPIRY_DAYS) -> Dict[str, Any]:
    """Migrate all key pairs in a region."""
    print(f"\n{'='*60}")
    print(f"Processing region: {region}")
    print(f"{'='*60}")
    
    key_pairs = get_key_pairs_in_region(region)
    
    if not key_pairs:
        print(f"No key pairs found in {region}")
        return {'total': 0, 'added': 0, 'skipped': 0, 'failed': 0}
    
    print(f"Found {len(key_pairs)} key pair(s) in {region}")
    
    stats = {'total': len(key_pairs), 'added': 0, 'skipped': 0, 'failed': 0}
    
    for key_pair in key_pairs:
        key_name = key_pair['KeyName']
        
        # Skip invalid key names
        if not key_name or not key_name.strip() or key_name.strip() == ',':
            print(f"⚠️  Skipping invalid key name: '{key_name}'")
            stats['skipped'] += 1
            continue
        
        # Check if already in DynamoDB (table is in ap-south-1)
        dynamodb = boto3.resource('dynamodb', region_name='ap-south-1')
        table = dynamodb.Table(table_name)
        
        try:
            response = table.get_item(
                Key={
                    'KeyName': key_name,
                    'Region': region
                }
            )
            if 'Item' in response:
                print(f"⏭️  Skipping {key_name} ({region}) - already in DynamoDB")
                stats['skipped'] += 1
                continue
        except Exception as e:
            print(f"⚠️  Error checking DynamoDB for {key_name}: {e}")
        
        # Estimate age
        created_date = estimate_key_age(key_pair)
        
        if created_date:
            age_days = (datetime.now(timezone.utc) - created_date).days
            print(f"📅 {key_name}: Estimated age {age_days} days")
        else:
            print(f"📅 {key_name}: Unknown age (assumed old)")
        
        # Check if private key exists in Secrets Manager
        try:
            secret_exists = check_secret_exists(key_name, region)
            if secret_exists:
                print(f"🔐 Private key already in Secrets Manager")
            else:
                print(f"⚠️  Private key NOT in Secrets Manager (cannot be recovered)")
        except Exception as e:
            print(f"⚠️  Could not check Secrets Manager (invalid key name?): {str(e)}")
            secret_exists = False
        
        # Add to DynamoDB
        if add_to_dynamodb(key_name, region, created_date, dry_run, table_name, expiry_days):
            stats['added'] += 1
        else:
            stats['failed'] += 1
    
    return stats


def main():
    parser = argparse.ArgumentParser(
        description='Migrate existing EC2 key pairs to KeyGuardian DynamoDB'
    )
    parser.add_argument(
        '--region',
        type=str,
        help='AWS region to process (e.g., ap-south-1)'
    )
    parser.add_argument(
        '--all-regions',
        action='store_true',
        help='Process all AWS regions'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Show what would be done without making changes'
    )
    parser.add_argument(
        '--table-name',
        type=str,
        default=TABLE_NAME,
        help=f'DynamoDB table name (default: {TABLE_NAME})'
    )
    parser.add_argument(
        '--expiry-days',
        type=int,
        default=KEY_EXPIRY_DAYS,
        help=f'Key expiry days (default: {KEY_EXPIRY_DAYS})'
    )
    
    args = parser.parse_args()
    
    if args.dry_run:
        print("🔍 DRY RUN MODE - No changes will be made\n")
    
    if not args.region and not args.all_regions:
        parser.error("Either --region or --all-regions must be specified")
    
    regions = []
    if args.all_regions:
        regions = get_all_regions()
        print(f"Processing all {len(regions)} regions")
    elif args.region:
        regions = [args.region]
    
    total_stats = {'total': 0, 'added': 0, 'skipped': 0, 'failed': 0}
    
    for region in regions:
        stats = migrate_region(region, args.dry_run, args.table_name, args.expiry_days)
        for key in total_stats:
            total_stats[key] += stats[key]
    
    # Summary
    print(f"\n{'='*60}")
    print("MIGRATION SUMMARY")
    print(f"{'='*60}")
    print(f"Total key pairs found: {total_stats['total']}")
    print(f"✅ Added to DynamoDB: {total_stats['added']}")
    print(f"⏭️  Skipped (already exists): {total_stats['skipped']}")
    print(f"❌ Failed: {total_stats['failed']}")
    print(f"{'='*60}")
    
    if args.dry_run:
        print("\nThis was a dry run. Run without --dry-run to apply changes.")
    else:
        print("\n✅ Migration complete!")
        print("\n⚠️  IMPORTANT NOTES:")
        print("1. Private keys for existing key pairs are NOT stored in Secrets Manager")
        print("2. Keys marked as EXPIRED will be deleted in the next cleanup run")
        print("3. Review the DynamoDB entries and update TTL if needed")
        print("4. Consider backing up important keys before cleanup runs")


if __name__ == '__main__':
    main()

