locals {
  reports_bucket_name = "${var.project_name}-reports"
  quarantine_queue_name = "${var.project_name}-quarantine"
  replay_queue_name = "${var.project_name}-replay"
  replay_dlq_name = "${var.project_name}-replay-dlq"
}
