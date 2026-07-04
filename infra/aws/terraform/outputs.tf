output "reports_bucket_name" {
  value = aws_s3_bucket.reports.bucket
}

output "quarantine_queue_url" {
  value = aws_sqs_queue.quarantine.url
}

output "replay_queue_url" {
  value = aws_sqs_queue.replay.url
}

output "replay_dlq_url" {
  value = aws_sqs_queue.replay_dlq.url
}

output "iam_policy_arn" {
  value = aws_iam_policy.event_guardian_access.arn
}
