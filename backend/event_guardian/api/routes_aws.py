from __future__ import annotations

from fastapi import APIRouter

from event_guardian.aws.cloudwatch_metrics import CloudWatchMetricsPublisher
from event_guardian.aws.health import aws_health_summary
from event_guardian.aws.s3_reports import S3ReportStorage
from event_guardian.aws.sqs_quarantine import SQSService

router = APIRouter(prefix="/api/aws", tags=["aws"])


@router.get("/health")
async def aws_health():
    return aws_health_summary()


@router.get("/s3/health")
async def aws_s3_health():
    return S3ReportStorage().health()


@router.get("/sqs/health")
async def aws_sqs_health():
    return SQSService().health()


@router.get("/cloudwatch/health")
async def aws_cloudwatch_health():
    return CloudWatchMetricsPublisher().health()


@router.get("/metrics/summary")
async def metrics_summary():
    return CloudWatchMetricsPublisher().summary()


@router.get("/sqs/quarantine-depth")
async def quarantine_depth():
    return SQSService().quarantine_depth()
