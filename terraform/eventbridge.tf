# EventBridge rule to capture CreateKeyPair events from CloudTrail
resource "aws_cloudwatch_event_rule" "key_pair_created" {
  name        = "${var.project_name}-key-pair-created"
  description = "Capture EC2 CreateKeyPair events from CloudTrail"

  event_pattern = jsonencode({
    source      = ["aws.ec2"]
    detail-type = ["AWS API Call via CloudTrail"]
    detail = {
      eventSource = ["ec2.amazonaws.com"]
      eventName   = ["CreateKeyPair"]
    }
  })

  tags = {
    Name = "${var.project_name}-key-pair-created"
  }
}

# EventBridge target - Lambda function
resource "aws_cloudwatch_event_target" "event_handler_target" {
  rule      = aws_cloudwatch_event_rule.key_pair_created.name
  target_id = "KeyGuardianEventHandler"
  arn       = aws_lambda_function.key_event_handler.arn
}

# Permission for EventBridge to invoke Lambda
resource "aws_lambda_permission" "eventbridge_invoke" {
  statement_id  = "AllowExecutionFromEventBridge"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.key_event_handler.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.key_pair_created.arn
}

# EventBridge rule for scheduled cleanup
resource "aws_cloudwatch_event_rule" "cleanup_schedule" {
  name                = "${var.project_name}-cleanup-schedule"
  description         = "Daily cleanup of expired EC2 key pairs"
  schedule_expression = var.cleanup_schedule

  tags = {
    Name = "${var.project_name}-cleanup-schedule"
  }
}

# EventBridge target - Cleanup Lambda function
resource "aws_cloudwatch_event_target" "cleanup_handler_target" {
  rule      = aws_cloudwatch_event_rule.cleanup_schedule.name
  target_id = "KeyGuardianCleanupHandler"
  arn       = aws_lambda_function.key_cleanup_handler.arn
}

# Permission for EventBridge to invoke cleanup Lambda
resource "aws_lambda_permission" "eventbridge_cleanup_invoke" {
  statement_id  = "AllowExecutionFromEventBridgeCleanup"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.key_cleanup_handler.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.cleanup_schedule.arn
}

