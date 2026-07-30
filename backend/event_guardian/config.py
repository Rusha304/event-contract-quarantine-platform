from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = Field(default="Event Contract Guardian", alias="APP_NAME")
    app_env: str = Field(default="local", alias="APP_ENV")
    backend_host: str = Field(default="127.0.0.1", alias="BACKEND_HOST")
    backend_port: int = Field(default=8000, alias="BACKEND_PORT")
    frontend_port: int = Field(default=5173, alias="FRONTEND_PORT")
    frontend_api_base_url: str = Field(default="http://127.0.0.1:8000", alias="FRONTEND_API_BASE_URL")

    database_url: str = Field(
        default="postgresql+asyncpg://event_guardian:event_guardian@localhost:5432/event_guardian",
        alias="DATABASE_URL",
    )
    redpanda_bootstrap_servers: str = Field(default="localhost:19092", alias="REDPANDA_BOOTSTRAP_SERVERS")

    aws_enabled: bool = Field(default=True, alias="AWS_ENABLED")
    aws_localstack: bool = Field(default=True, alias="AWS_LOCALSTACK")
    aws_region: str = Field(default="us-west-2", alias="AWS_REGION")
    aws_endpoint_url: str = Field(default="http://localhost:4566", alias="AWS_ENDPOINT_URL")
    aws_access_key_id: str = Field(default="test", alias="AWS_ACCESS_KEY_ID")
    aws_secret_access_key: str = Field(default="test", alias="AWS_SECRET_ACCESS_KEY")
    aws_s3_reports_bucket: str = Field(default="event-contract-guardian-reports-local", alias="AWS_S3_REPORTS_BUCKET")
    aws_sqs_quarantine_queue_name: str = Field(default="event-contract-guardian-quarantine-local", alias="AWS_SQS_QUARANTINE_QUEUE_NAME")
    aws_sqs_replay_queue_name: str = Field(default="event-contract-guardian-replay-local", alias="AWS_SQS_REPLAY_QUEUE_NAME")
    aws_sqs_replay_dlq_name: str = Field(default="event-contract-guardian-replay-dlq-local", alias="AWS_SQS_REPLAY_DLQ_NAME")
    aws_cloudwatch_namespace: str = Field(default="EventContractGuardian", alias="AWS_CLOUDWATCH_NAMESPACE")

    reports_dir: Path = Field(default=Path("reports"), alias="REPORTS_DIR")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_base_url: str = Field(default="", alias="OPENAI_BASE_URL")
    ollama_base_url: str = Field(default="http://localhost:11434", alias="OLLAMA_BASE_URL")
    ollama_model: str = Field(default="llama3.1", alias="OLLAMA_MODEL")
    llm_provider: str = Field(default="local", alias="LLM_PROVIDER")

    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    validation_batch_size: int = Field(default=100, alias="VALIDATION_BATCH_SIZE")
    producer_quality_window_minutes: int = Field(default=60, alias="PRODUCER_QUALITY_WINDOW_MINUTES")
    anomaly_min_event_count: int = Field(default=20, alias="ANOMALY_MIN_EVENT_COUNT")

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", populate_by_name=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.reports_dir.mkdir(parents=True, exist_ok=True)
    (settings.reports_dir / "generated").mkdir(parents=True, exist_ok=True)
    return settings
