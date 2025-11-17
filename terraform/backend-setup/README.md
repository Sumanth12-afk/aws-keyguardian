# Terraform Backend Setup

This directory contains Terraform code to create the S3 bucket and DynamoDB table for storing Terraform state.

## Why Separate Backend Setup?

The S3 bucket needs to exist **before** you can configure it as a backend. This is a chicken-and-egg problem, so we create the backend infrastructure first using local state, then configure the main infrastructure to use it.

## Prerequisites

- AWS CLI configured with appropriate credentials
- Terraform >= 1.0 installed

## Step 1: Configure Variables

Create `terraform.tfvars`:

```bash
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars` and set a globally unique bucket name:

```hcl
state_bucket_name = "keyguardian-tfstate-135459819872"  # Use your AWS account ID
lock_table_name = "terraform-state-locks"
region = "ap-south-1"
environment = "prod"
```

**Important**: S3 bucket names must be globally unique across all AWS accounts. Use your account ID or company name as a prefix.

## Step 2: Initialize and Apply

```bash
# Initialize Terraform
terraform init

# Review what will be created
terraform plan

# Create the backend resources
terraform apply
```

This will create:
- S3 bucket with versioning, encryption, and lifecycle policies
- DynamoDB table for state locking
- Public access blocking on the bucket

## Step 3: Copy Backend Configuration

After successful creation, Terraform will output the backend configuration:

```bash
terraform output backend_config
```

Copy the output and update `../versions.tf` in the main Terraform directory.

## Step 4: Update Main Terraform Configuration

Go to the main Terraform directory (`../`) and update `versions.tf`:

```hcl
backend "s3" {
  bucket         = "keyguardian-tfstate-135459819872"  # From output
  key            = "keyguardian/terraform.tfstate"
  region         = "ap-south-1"
  encrypt        = true
  dynamodb_table = "terraform-state-locks"
}
```

## Step 5: Initialize Main Terraform with Backend

```bash
cd ..  # Go back to main terraform directory
terraform init
```

Terraform will ask if you want to migrate state. Type `yes` if you already have local state.

## Resources Created

| Resource | Purpose |
|----------|---------|
| S3 Bucket | Store Terraform state files |
| S3 Versioning | Keep history of state file changes |
| S3 Encryption | Encrypt state files at rest |
| S3 Public Access Block | Prevent public access to state |
| S3 Lifecycle Policy | Delete old versions after 90 days |
| DynamoDB Table | State locking to prevent concurrent modifications |

## Costs

- **S3**: Minimal (few KB of state file)
- **DynamoDB**: Free tier eligible (PAY_PER_REQUEST billing)
- **Total**: < $1/month typically

## Cleanup

If you want to delete the backend resources:

```bash
# WARNING: This will delete your Terraform state storage!
terraform destroy
```

**Note**: Make sure you've backed up or migrated your state files before destroying the backend.

## Best Practices

1. **Never commit `terraform.tfvars`** with sensitive values
2. **Enable MFA Delete** on the S3 bucket for production (manual step via AWS CLI)
3. **Use separate buckets** for different environments (dev/staging/prod)
4. **Backup state files** regularly
5. **Use state locking** to prevent concurrent modifications (already configured)

## Troubleshooting

### Bucket name already exists
S3 bucket names are globally unique. Choose a different name or add your account ID as suffix.

### Access denied
Ensure your AWS credentials have permissions to create S3 buckets and DynamoDB tables.

### State locking issues
If you see "Error locking state", check that the DynamoDB table exists and your IAM user has permissions.

