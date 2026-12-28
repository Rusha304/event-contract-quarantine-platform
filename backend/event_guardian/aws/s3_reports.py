from __future__ import annotations

import shutil
from pathlib import Path

import structlog

from event_guardian.aws.client import s3_client
from event_guardian.config import Settings, get_settings

logger = structlog.get_logger(__name__)


class S3ReportStorage:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.client = s3_client(self.settings)

    def ensure_bucket(self) -> str:
        bucket = self.settings.aws_s3_reports_bucket
        try:
            self.client.head_bucket(Bucket=bucket)
        except Exception:
            if not self.settings.aws_localstack:
                raise  # Terraform creates the bucket on real AWS
            create_kwargs: dict = {"Bucket": bucket}
            if self.settings.aws_region != "us-east-1":
                create_kwargs["CreateBucketConfiguration"] = {"LocationConstraint": self.settings.aws_region}
            self.client.create_bucket(**create_kwargs)
            logger.info("s3_bucket_created", bucket=bucket)
        return bucket

    def upload_report(self, local_path: str | Path, key: str) -> dict[str, str]:
        local_file = Path(local_path)
        try:
            bucket = self.ensure_bucket()
            self.client.upload_file(str(local_file), bucket, key)
            logger.info("s3_report_uploaded", bucket=bucket, key=key)
            return {"bucket": bucket, "key": key}
        except Exception as exc:  # pragma: no cover
            fallback_root = self.settings.reports_dir / "generated" / "s3-fallback"
            fallback_target = fallback_root / key
            fallback_target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(local_file, fallback_target)
            logger.warning("s3_report_upload_fallback", key=key, error=str(exc))
            return {"bucket": f"{self.settings.aws_s3_reports_bucket}-fallback", "key": key}

    def health(self) -> dict:
        try:
            bucket = self.ensure_bucket()
            self.client.list_objects_v2(Bucket=bucket, MaxKeys=5)
            return {"ok": True, "bucket": bucket}
        except Exception as exc:  # pragma: no cover
            return {"ok": False, "error": str(exc)}

    def download_url(self, key: str, expires_in: int = 3600) -> str:
        bucket = self.settings.aws_s3_reports_bucket
        try:
            return self.client.generate_presigned_url(
                "get_object",
                Params={"Bucket": bucket, "Key": key},
                ExpiresIn=expires_in,
            )
        except Exception:
            fallback_target = (self.settings.reports_dir / "generated" / "s3-fallback" / key).resolve()
            return fallback_target.as_uri()
