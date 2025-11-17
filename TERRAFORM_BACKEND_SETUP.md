# Setting Up Terraform S3 Backend

## Quick Start

### Option 1: Use Local State (Simplest)

Keep the backend block commented out in `terraform/versions.tf`. State will be stored locally in `terraform.tfstate`.

**Pros**: Simple, no setup needed  
**Cons**: Not suitable for teams, no state locking, state stored locally

### Option 2: Use S3 Backend (Recommended for Production)

Set up S3 backend for remote state storage with locking.

**Pros**: Team collaboration, state locking, versioning, backup  
**Cons**: Requires initial setup

## Setting Up S3 Backend

### Step 1: Create Backend Infrastructure

```bash
cd terraform/backend-setup

# Create terraform.tfvars
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars` with a unique bucket name:

```hcl
state_bucket_name = "keyguardian-tfstate-135459819872"  # Use your AWS account ID
region = "ap-south-1"
```

**Get your AWS Account ID**:
```bash
aws sts get-caller-identity --query Account --output text
```

### Step 2: Deploy Backend Resources

```bash
# Initialize and apply
terraform init
terraform plan
terraform apply
```

This creates:
- S3 bucket for state storage (encrypted, versioned)
- DynamoDB table for state locking

### Step 3: Get Backend Configuration

```bash
terraform output backend_config
```

Copy the output.

### Step 4: Configure Main Terraform

Go back to main terraform directory and edit `versions.tf`:

```bash
cd ..  # Back to terraform directory
```

Uncomment and update the backend block in `versions.tf`:

```hcl
backend "s3" {
  bucket         = "keyguardian-tfstate-135459819872"  # Your bucket name
  key            = "keyguardian/terraform.tfstate"
  region         = "ap-south-1"
  encrypt        = true
  dynamodb_table = "terraform-state-locks"
}
```

### Step 5: Initialize with Backend

```bash
terraform init
```

If you have existing local state, Terraform will ask to migrate it. Type `yes`.

## For Now (Quick Start)

If you want to deploy quickly without setting up S3 backend:

1. Keep the backend block commented in `versions.tf`
2. Run `terraform init` and `terraform apply` as normal
3. State will be stored locally in `terraform.tfstate`

You can migrate to S3 backend later.

## Comparison

| Feature | Local State | S3 Backend |
|---------|-------------|------------|
| Setup complexity | Simple | Moderate |
| Team collaboration | No | Yes |
| State locking | No | Yes (DynamoDB) |
| Version history | No | Yes (S3 versioning) |
| Backup | Manual | Automatic |
| Cost | Free | ~$1/month |
| Recommended for | Testing, single user | Production, teams |

## Current Status

Your `versions.tf` has the backend block **commented out**, so you're using **local state** by default. This is fine for getting started.

## Next Steps

1. For now: Run `terraform init` and `terraform apply` (uses local state)
2. Later: Follow the S3 backend setup steps above to migrate to remote state

See `terraform/backend-setup/README.md` for detailed instructions on S3 backend setup.

