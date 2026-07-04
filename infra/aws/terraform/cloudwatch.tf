resource "aws_cloudwatch_log_group" "event_guardian" {
  name              = "/event-contract-guardian/application"
  retention_in_days = 14
  tags              = var.tags
}
