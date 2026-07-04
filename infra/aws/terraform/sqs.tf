resource "aws_sqs_queue" "replay_dlq" {
  name                      = local.replay_dlq_name
  message_retention_seconds = 1209600
  tags                      = var.tags
}

resource "aws_sqs_queue" "quarantine" {
  name                      = local.quarantine_queue_name
  message_retention_seconds = 1209600
  tags                      = var.tags
}

resource "aws_sqs_queue" "replay" {
  name                      = local.replay_queue_name
  message_retention_seconds = 1209600
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.replay_dlq.arn
    maxReceiveCount     = 5
  })
  tags = var.tags
}
