data "aws_iam_policy_document" "event_guardian_access" {
  statement {
    sid    = "AllowReportsBucketAccess"
    effect = "Allow"
    actions = [
      "s3:PutObject",
      "s3:GetObject",
      "s3:ListBucket",
    ]
    resources = [
      aws_s3_bucket.reports.arn,
      "${aws_s3_bucket.reports.arn}/*",
    ]
  }

  statement {
    sid    = "AllowQueueAccess"
    effect = "Allow"
    actions = [
      "sqs:SendMessage",
      "sqs:ReceiveMessage",
      "sqs:GetQueueAttributes",
      "sqs:PurgeQueue",
    ]
    resources = [
      aws_sqs_queue.quarantine.arn,
      aws_sqs_queue.replay.arn,
      aws_sqs_queue.replay_dlq.arn,
    ]
  }

  statement {
    sid    = "AllowCloudWatchMetrics"
    effect = "Allow"
    actions = [
      "cloudwatch:PutMetricData",
      "cloudwatch:ListMetrics",
      "logs:CreateLogStream",
      "logs:PutLogEvents",
      "logs:DescribeLogStreams",
    ]
    resources = ["*"]
  }
}

resource "aws_iam_policy" "event_guardian_access" {
  name   = "${var.project_name}-access"
  policy = data.aws_iam_policy_document.event_guardian_access.json
}
