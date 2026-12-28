from __future__ import annotations

import re
from pathlib import Path

from event_guardian.aws.client import _client_kwargs
from event_guardian.aws.cloudwatch_metrics import CloudWatchMetricsPublisher
from event_guardian.aws.s3_reports import S3ReportStorage
from event_guardian.aws.sqs_quarantine import SQSService
from event_guardian.config import Settings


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


class RecordingClient:
    """Records the name of every AWS call."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def __getattr__(self, name):
        def call(**_kwargs):
            self.calls.append(name)
            return {"QueueUrl": "url", "MessageId": "id", "Messages": [], "Attributes": {}}

        return call


def test_real_aws_sqs_calls_are_all_allowed_by_the_iam_policy():
    sqs = SQSService(Settings(AWS_LOCALSTACK=False))
    sqs.client = RecordingClient()
    sqs.send_quarantine_event({"hello": "world"})
    sqs.send_replay_event({"hello": "world"})
    sqs.quarantine_depth()
    sqs.inspect_messages()

    used = {"sqs:" + "".join(part.title() for part in name.split("_")) for name in sqs.client.calls}
    allowed = set(re.findall(r'"(sqs:\w+)"', Path("infra/aws/terraform/iam.tf").read_text()))
    assert used == allowed


def test_placeholder_keys_are_not_sent_to_real_aws():
    real = Settings(AWS_LOCALSTACK=False, AWS_ACCESS_KEY_ID="test")
    local = Settings(AWS_LOCALSTACK=True, AWS_ACCESS_KEY_ID="test")
    assert "aws_access_key_id" not in _client_kwargs(real)
    assert _client_kwargs(local)["aws_access_key_id"] == "test"
