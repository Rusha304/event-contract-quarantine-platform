from __future__ import annotations

from event_guardian.aws.cloudwatch_metrics import CloudWatchMetricsPublisher
from event_guardian.aws.s3_reports import S3ReportStorage
from event_guardian.aws.sqs_quarantine import SQSService


def aws_health_summary() -> dict:
    s3 = S3ReportStorage().health()
    sqs = SQSService().health()
    cloudwatch = CloudWatchMetricsPublisher().health()
    return {
        "ok": all(item.get("ok") for item in [s3, sqs, cloudwatch]),
        "s3": s3,
        "sqs": sqs,
        "cloudwatch": cloudwatch,
    }
