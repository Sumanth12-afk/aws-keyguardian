# Lambda deployment package
data "archive_file" "lambda_zip" {
  type        = "zip"
  source_dir  = "${path.module}/../lambda"
  output_path = "${path.module}/lambda_package.zip"
  excludes    = ["__pycache__", "*.pyc", ".pytest_cache"]
}

# IAM role for event handler Lambda
resource "aws_iam_role" "event_handler_role" {
  name = "${var.project_name}-event-handler-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
        Action = "sts:AssumeRole"
      }
    ]
  })

  tags = {
    Name = "${var.project_name}-event-handler-role"
  }
}

# IAM policy for event handler Lambda
resource "aws_iam_role_policy" "event_handler_policy" {
  name = "${var.project_name}-event-handler-policy"
  role = aws_iam_role.event_handler_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]
        Resource = "arn:aws:logs:${var.aws_region}:*:*"
      },
      {
        Effect = "Allow"
        Action = [
          "secretsmanager:CreateSecret",
          "secretsmanager:PutSecretValue",
          "secretsmanager:GetSecretValue",
          "secretsmanager:DescribeSecret",
          "secretsmanager:TagResource"
        ]
        Resource = [
          data.aws_secretsmanager_secret.gmail_password.arn,
          "arn:aws:secretsmanager:${var.aws_region}:*:secret:${var.secrets_prefix}*"
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "kms:Decrypt",
          "kms:DescribeKey",
          "kms:Encrypt",
          "kms:GenerateDataKey"
        ]
        Resource = aws_kms_key.keyguardian.arn
      },
      {
        Effect = "Allow"
        Action = [
          "dynamodb:PutItem",
          "dynamodb:GetItem",
          "dynamodb:UpdateItem",
          "dynamodb:Query"
        ]
        Resource = aws_dynamodb_table.audit_log.arn
      },
      {
        Effect = "Allow"
        Action = [
          "ec2:DescribeKeyPairs",
          "ec2:DescribeTags"
        ]
        Resource = "*"
      }
    ]
  })
}

# IAM role for cleanup handler Lambda
resource "aws_iam_role" "cleanup_handler_role" {
  name = "${var.project_name}-cleanup-handler-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
        Action = "sts:AssumeRole"
      }
    ]
  })

  tags = {
    Name = "${var.project_name}-cleanup-handler-role"
  }
}

# IAM policy for cleanup handler Lambda
resource "aws_iam_role_policy" "cleanup_handler_policy" {
  name = "${var.project_name}-cleanup-handler-policy"
  role = aws_iam_role.cleanup_handler_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]
        Resource = "arn:aws:logs:${var.aws_region}:*:*"
      },
      {
        Effect = "Allow"
        Action = [
          "dynamodb:Query",
          "dynamodb:Scan",
          "dynamodb:GetItem",
          "dynamodb:DeleteItem"
        ]
        Resource = aws_dynamodb_table.audit_log.arn
      },
      {
        Effect = "Allow"
        Action = [
          "ec2:DescribeKeyPairs",
          "ec2:DeleteKeyPair"
        ]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "secretsmanager:DeleteSecret",
          "secretsmanager:DescribeSecret",
          "secretsmanager:GetSecretValue"
        ]
        Resource = "arn:aws:secretsmanager:${var.aws_region}:*:secret:${var.secrets_prefix}*"
      },
      {
        Effect = "Allow"
        Action = [
          "kms:Decrypt",
          "kms:DescribeKey"
        ]
        Resource = aws_kms_key.keyguardian.arn
      },
      {
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue"
        ]
        Resource = data.aws_secretsmanager_secret.gmail_password.arn
      }
    ]
  })
}

# Event Handler Lambda function
resource "aws_lambda_function" "key_event_handler" {
  filename         = data.archive_file.lambda_zip.output_path
  function_name    = "${var.project_name}-event-handler"
  role             = aws_iam_role.event_handler_role.arn
  handler          = "key_event_handler.lambda_handler"
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  runtime          = "python3.11"
  timeout          = 60
  memory_size      = 256

  environment {
    variables = {
      GMAIL_USER                = var.gmail_user
      GMAIL_PASSWORD_SECRET     = var.gmail_password_secret_name
      ALERT_RECEIVER            = var.alert_receiver
      KEY_EXPIRY_DAYS           = var.key_expiry_days
      KMS_KEY_ALIAS             = var.kms_key_alias
      TABLE_NAME                = var.table_name
      SECRETS_PREFIX            = var.secrets_prefix
      KEY_NAMING_PATTERN        = var.key_naming_pattern
      REQUIRED_TAGS             = join(",", var.required_tags)
    }
  }

  tags = {
    Name = "${var.project_name}-event-handler"
  }
}

# Cleanup Handler Lambda function
resource "aws_lambda_function" "key_cleanup_handler" {
  filename         = data.archive_file.lambda_zip.output_path
  function_name    = "${var.project_name}-cleanup-handler"
  role             = aws_iam_role.cleanup_handler_role.arn
  handler          = "key_cleanup_handler.lambda_handler"
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  runtime          = "python3.11"
  timeout          = 300
  memory_size      = 256

  environment {
    variables = {
      GMAIL_USER            = var.gmail_user
      GMAIL_PASSWORD_SECRET = var.gmail_password_secret_name
      ALERT_RECEIVER        = var.alert_receiver
      KEY_EXPIRY_DAYS       = var.key_expiry_days
      KMS_KEY_ALIAS         = var.kms_key_alias
      TABLE_NAME            = var.table_name
      SECRETS_PREFIX        = var.secrets_prefix
    }
  }

  tags = {
    Name = "${var.project_name}-cleanup-handler"
  }
}

