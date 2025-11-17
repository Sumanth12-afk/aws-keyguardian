# KeyGuardian Migration Scripts

This directory contains scripts for migrating existing EC2 key pairs into KeyGuardian.

## migrate_existing_keypairs.py

Imports existing EC2 key pairs into KeyGuardian's DynamoDB audit log so they can be managed by the system.

### Prerequisites

```bash
pip install boto3
```

### Usage

#### Migrate key pairs in a specific region:

```bash
python scripts/migrate_existing_keypairs.py --region ap-south-1
```

#### Migrate key pairs in all regions:

```bash
python scripts/migrate_existing_keypairs.py --all-regions
```

#### Dry run (see what would be done):

```bash
python scripts/migrate_existing_keypairs.py --all-regions --dry-run
```

#### Custom table name and expiry:

```bash
python scripts/migrate_existing_keypairs.py \
  --all-regions \
  --table-name keyguardian-audit-log \
  --expiry-days 90
```

### What it does

1. **Discovers key pairs**: Finds all EC2 key pairs in specified region(s)
2. **Checks DynamoDB**: Skips key pairs already in the audit log
3. **Estimates age**: Since EC2 doesn't store creation dates, it:
   - Checks for creation date tags (if any)
   - Assumes unknown-age keys are old (created before KeyGuardian)
4. **Adds to DynamoDB**: Creates audit log entries with:
   - Status: `ACTIVE` or `EXPIRED` (based on estimated age)
   - Creator: `migration-script`
   - TTL: Calculated based on creation date or current date + 90 days
5. **Checks Secrets Manager**: Reports if private keys exist (they usually won't for old keys)

### Important Notes

⚠️ **Private Keys**: Existing key pairs created before KeyGuardian won't have their private keys in Secrets Manager. The script will report this, but cannot recover the private keys.

⚠️ **Expired Keys**: Keys estimated to be >90 days old will be marked as `EXPIRED` and will be deleted in the next cleanup run. Review these before running cleanup!

⚠️ **Creation Dates**: EC2 doesn't store creation dates for key pairs. The script uses heuristics:
- If no creation date is found, keys are assumed to be old
- You may want to manually review and update TTL values in DynamoDB

### Example Output

```
============================================================
Processing region: ap-south-1
============================================================
Found 3 key pair(s) in ap-south-1
📅 prod-devops-john-keypair: Unknown age (assumed old)
⚠️  Private key NOT in Secrets Manager (cannot be recovered)
✅ Added prod-devops-john-keypair (ap-south-1) to DynamoDB - Status: EXPIRED

============================================================
MIGRATION SUMMARY
============================================================
Total key pairs found: 3
✅ Added to DynamoDB: 3
⏭️  Skipped (already exists): 0
❌ Failed: 0
============================================================
```

### After Migration

1. **Review DynamoDB**: Check the imported entries:
   ```bash
   aws dynamodb scan --table-name keyguardian-audit-log \
     --filter-expression "contains(CreatorPrincipal, :migration)" \
     --expression-attribute-values '{":migration":{"S":"migration-script"}}'
   ```

2. **Update TTL if needed**: For important keys, you may want to extend the TTL:
   ```bash
   # Use AWS Console or CLI to update TTL values
   ```

3. **Backup important keys**: If you have private keys for important key pairs, consider backing them up before cleanup runs

4. **Test cleanup**: Run cleanup handler manually first to see what would be deleted:
   ```bash
   aws lambda invoke \
     --function-name keyguardian-cleanup-handler \
     --payload '{}' \
     response.json
   ```

## Manual Import (Alternative)

If you prefer to manually import specific key pairs, you can use AWS CLI:

```bash
aws dynamodb put-item \
  --table-name keyguardian-audit-log \
  --item '{
    "KeyName": {"S": "my-key-pair"},
    "Region": {"S": "ap-south-1"},
    "Status": {"S": "ACTIVE"},
    "CreatorARN": {"S": "manual-import"},
    "CreatorType": {"S": "Manual"},
    "CreatorPrincipal": {"S": "manual-import"},
    "CreatedAt": {"S": "2024-01-01T00:00:00+00:00"},
    "LastUpdated": {"S": "2024-01-15T12:00:00+00:00"},
    "TTL": {"N": "1735689600"},
    "EventID": {"S": "manual-import"},
    "ValidationStatus": {"S": "MANUAL"},
    "ValidationErrors": {"L": []}
  }'
```

