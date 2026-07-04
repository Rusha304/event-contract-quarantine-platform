from __future__ import annotations

from collections import deque
from typing import Any

import httpx
import structlog

from event_guardian.aws.client import cloudwatch_client
from event_guardian.config import Settings, get_settings

logger = structlog.get_logger(__name__)


class CloudWatchMetricsPublisher:
    _shared_recent_metrics: deque[dict[str, Any]] = deque(maxlen=200)

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.client = cloudwatch_client(self.settings)
        self.recent_metrics = self._shared_recent_metrics

    def _localstack_query(self, action: str, extra_fields: dict[str, str] | None = None) -> bool:
        payload = {
            "Action": action,
            "Version": "2010-08-01",
        }
        if extra_fields:
            payload.update(extra_fields)
        response = httpx.post(
            self.settings.aws_endpoint_url.rstrip("/") + "/",
            data=payload,
            timeout=5,
        )
        response.raise_for_status()
        return True

    def publish_metric(self, name: str, value: float, dimensions: dict[str, str] | None = None, unit: str = "Count") -> bool:
        dimensions = dimensions or {}
        datum = {
            "MetricName": name,
            "Value": value,
            "Unit": unit,
            "Dimensions": [{"Name": key, "Value": val} for key, val in dimensions.items()],
        }
        self.recent_metrics.append(datum)
        try:
            if self.settings.aws_localstack:
                payload = {
                    "Namespace": self.settings.aws_cloudwatch_namespace,
                    "MetricData.member.1.MetricName": name,
                    "MetricData.member.1.Value": str(value),
                    "MetricData.member.1.Unit": unit,
                }
                for index, (key, val) in enumerate(dimensions.items(), start=1):
                    payload[f"MetricData.member.1.Dimensions.member.{index}.Name"] = key
                    payload[f"MetricData.member.1.Dimensions.member.{index}.Value"] = val
                self._localstack_query("PutMetricData", payload)
            else:
                self.client.put_metric_data(
                    Namespace=self.settings.aws_cloudwatch_namespace,
                    MetricData=[datum],
                )
            logger.info("cloudwatch_metric_published", metric=name, value=value)
            return True
        except Exception as exc:  # pragma: no cover
            logger.warning("cloudwatch_publish_failed", metric=name, error=str(exc))
            return False

    def summary(self) -> dict[str, Any]:
        return {"namespace": self.settings.aws_cloudwatch_namespace, "recent_metrics": list(self.recent_metrics)}

    def health(self) -> dict[str, Any]:
        try:
            if self.settings.aws_localstack:
                self._localstack_query(
                    "ListMetrics",
                    {"Namespace": self.settings.aws_cloudwatch_namespace},
                )
            else:
                self.client.list_metrics(Namespace=self.settings.aws_cloudwatch_namespace)
            return {"ok": True, "namespace": self.settings.aws_cloudwatch_namespace}
        except Exception as exc:  # pragma: no cover
            return {"ok": False, "error": str(exc)}
