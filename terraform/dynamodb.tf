# DynamoDB table for audit logging
resource "aws_dynamodb_table" "audit_log" {
  name           = var.table_name
  billing_mode   = "PAY_PER_REQUEST"
  hash_key       = "KeyName"
  range_key      = "Region"

  attribute {
    name = "KeyName"
    type = "S"
  }

  attribute {
    name = "Region"
    type = "S"
  }

  # TTL attribute for automatic cleanup
  ttl {
    attribute_name = "TTL"
    enabled        = true
  }

  point_in_time_recovery {
    enabled = true
  }

  server_side_encryption {
    enabled     = true
    kms_key_arn = aws_kms_key.keyguardian.arn
  }

  tags = {
    Name = "${var.project_name}-audit-log"
  }
}

