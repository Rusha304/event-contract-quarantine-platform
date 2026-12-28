from __future__ import annotations

from pathlib import Path
from typing import Any

import orjson
import structlog

from event_guardian.aws.client import sqs_client
from event_guardian.config import Settings, get_settings

logger = structlog.get_logger(__name__)


class SQSService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.client = sqs_client(self.settings)
        self.fallback_dir = self.settings.reports_dir / "generated" / "sqs-fallback"
        self.fallback_dir.mkdir(parents=True, exist_ok=True)

    def _fallback_path(self, queue_name: str) -> Path:
        return self.fallback_dir / f"{queue_name}.json"

    def _read_fallback_messages(self, queue_name: str) -> list[dict[str, Any]]:
        path = self._fallback_path(queue_name)
        if not path.exists():
            return []
        return orjson.loads(path.read_bytes())

    def _write_fallback_messages(self, queue_name: str, items: list[dict[str, Any]]) -> None:
        self._fallback_path(queue_name).write_bytes(orjson.dumps(items))

    def ensure_queues(self) -> dict[str, str]:
        """Return the queue URLs. Queues are created here only on LocalStack.

        On real AWS, Terraform creates them and the app has no permission to.
        """
        if not self.settings.aws_localstack:
            return {
                "quarantine": self._queue_url(self.settings.aws_sqs_quarantine_queue_name),
                "replay": self._queue_url(self.settings.aws_sqs_replay_queue_name),
                "replay_dlq": self._queue_url(self.settings.aws_sqs_replay_dlq_name),
            }
        dlq_url = self.client.create_queue(QueueName=self.settings.aws_sqs_replay_dlq_name)["QueueUrl"]
        dlq_arn = self.client.get_queue_attributes(QueueUrl=dlq_url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
        quarantine_url = self.client.create_queue(QueueName=self.settings.aws_sqs_quarantine_queue_name)["QueueUrl"]
        replay_url = self.client.create_queue(
            QueueName=self.settings.aws_sqs_replay_queue_name,
            Attributes={
                "RedrivePolicy": orjson.dumps(
                    {"deadLetterTargetArn": dlq_arn, "maxReceiveCount": "5"}
                ).decode()
            },
        )["QueueUrl"]
        return {"quarantine": quarantine_url, "replay": replay_url, "replay_dlq": dlq_url}

    def _queue_url(self, queue_name: str) -> str:
        return self.client.get_queue_url(QueueName=queue_name)["QueueUrl"]

    def send_quarantine_event(self, message: dict[str, Any]) -> str | None:
        try:
            self.ensure_queues()
            response = self.client.send_message(
                QueueUrl=self._queue_url(self.settings.aws_sqs_quarantine_queue_name),
                MessageBody=orjson.dumps(message).decode(),
            )
            return response.get("MessageId")
        except Exception as exc:  # pragma: no cover
            logger.warning("sqs_quarantine_send_failed", error=str(exc))
            items = self._read_fallback_messages(self.settings.aws_sqs_quarantine_queue_name)
            message_id = f"fallback-{len(items) + 1}"
            items.append({"MessageId": message_id, "Body": message})
            self._write_fallback_messages(self.settings.aws_sqs_quarantine_queue_name, items)
            return message_id

    def send_replay_event(self, message: dict[str, Any]) -> str | None:
        try:
            self.ensure_queues()
            response = self.client.send_message(
                QueueUrl=self._queue_url(self.settings.aws_sqs_replay_queue_name),
                MessageBody=orjson.dumps(message).decode(),
            )
            return response.get("MessageId")
        except Exception as exc:  # pragma: no cover
            logger.warning("sqs_replay_send_failed", error=str(exc))
            items = self._read_fallback_messages(self.settings.aws_sqs_replay_queue_name)
            message_id = f"fallback-{len(items) + 1}"
            items.append({"MessageId": message_id, "Body": message})
            self._write_fallback_messages(self.settings.aws_sqs_replay_queue_name, items)
            return message_id

    def quarantine_depth(self) -> dict[str, Any]:
        try:
            self.ensure_queues()
            url = self._queue_url(self.settings.aws_sqs_quarantine_queue_name)
            attrs = self.client.get_queue_attributes(QueueUrl=url, AttributeNames=["ApproximateNumberOfMessages"])
            count = int(attrs["Attributes"].get("ApproximateNumberOfMessages", "0"))
            return {"queue_name": self.settings.aws_sqs_quarantine_queue_name, "depth": count}
        except Exception:
            count = len(self._read_fallback_messages(self.settings.aws_sqs_quarantine_queue_name))
            return {"queue_name": self.settings.aws_sqs_quarantine_queue_name, "depth": count, "mode": "fallback"}

    def inspect_messages(self, max_messages: int = 10) -> list[dict[str, Any]]:
        try:
            self.ensure_queues()
            url = self._queue_url(self.settings.aws_sqs_quarantine_queue_name)
            response = self.client.receive_message(QueueUrl=url, MaxNumberOfMessages=max_messages, VisibilityTimeout=1)
            items = []
            for message in response.get("Messages", []):
                items.append({
                    "message_id": message.get("MessageId"),
                    "body": orjson.loads(message["Body"]),
                })
            return items
        except Exception:
            return [
                {"message_id": item["MessageId"], "body": item["Body"]}
                for item in self._read_fallback_messages(self.settings.aws_sqs_quarantine_queue_name)[:max_messages]
            ]

    def purge(self) -> None:
        try:
            self.ensure_queues()
            for name in [
                self.settings.aws_sqs_quarantine_queue_name,
                self.settings.aws_sqs_replay_queue_name,
                self.settings.aws_sqs_replay_dlq_name,
            ]:
                self.client.purge_queue(QueueUrl=self._queue_url(name))
        except Exception:
            for name in [
                self.settings.aws_sqs_quarantine_queue_name,
                self.settings.aws_sqs_replay_queue_name,
                self.settings.aws_sqs_replay_dlq_name,
            ]:
                self._write_fallback_messages(name, [])

    def health(self) -> dict[str, Any]:
        try:
            urls = self.ensure_queues()
            return {"ok": True, "queues": urls, **self.quarantine_depth()}
        except Exception as exc:  # pragma: no cover
            return {"ok": False, "error": str(exc)}
