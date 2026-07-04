from __future__ import annotations

import json

from event_guardian.aws.s3_reports import S3ReportStorage
from event_guardian.aws.sqs_quarantine import SQSService
from event_guardian.config import get_settings


def main() -> None:
    settings = get_settings()
    bucket = S3ReportStorage(settings).ensure_bucket()
    queues = SQSService(settings).ensure_queues()
    print(json.dumps({
        "bucket": bucket,
        "queues": queues,
        "endpoint_url": settings.aws_endpoint_url,
        "region": settings.aws_region,
    }, indent=2))


if __name__ == "__main__":
    main()
