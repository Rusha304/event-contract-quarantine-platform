from __future__ import annotations

from event_guardian.aws.cloudwatch_metrics import CloudWatchMetricsPublisher
from event_guardian.aws.s3_reports import S3ReportStorage
from event_guardian.aws.sqs_quarantine import SQSService


def test_cloudwatch_publisher_does_not_crash():
    publisher = CloudWatchMetricsPublisher()
    assert publisher.publish_metric("EventsIngested", 1, {"Environment": "test"}) in {True, False}
    assert publisher.summary()["recent_metrics"]


def test_sqs_fallback_and_health_work():
    sqs = SQSService()
    message_id = sqs.send_quarantine_event({"hello": "world"})
    assert message_id is not None
    assert isinstance(sqs.health(), dict)


def test_s3_health_endpoint_shape():
    assert isinstance(S3ReportStorage().health(), dict)
