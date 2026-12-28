from __future__ import annotations

import boto3
from botocore.config import Config

from event_guardian.config import Settings, get_settings


def _client_kwargs(settings: Settings) -> dict:
    kwargs: dict = {"region_name": settings.aws_region}
    if settings.aws_localstack:
        kwargs["endpoint_url"] = settings.aws_endpoint_url
    # On real AWS, skip the "test" placeholder so that boto3 finds the IAM role.
    if settings.aws_localstack or settings.aws_access_key_id not in {"", "test"}:
        kwargs["aws_access_key_id"] = settings.aws_access_key_id
        kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
    kwargs["config"] = Config(connect_timeout=1, read_timeout=1, retries={"max_attempts": 0})
    return kwargs


def s3_client(settings: Settings | None = None):
    settings = settings or get_settings()
    return boto3.client("s3", **_client_kwargs(settings))


def sqs_client(settings: Settings | None = None):
    settings = settings or get_settings()
    return boto3.client("sqs", **_client_kwargs(settings))


def cloudwatch_client(settings: Settings | None = None):
    settings = settings or get_settings()
    return boto3.client("cloudwatch", **_client_kwargs(settings))
