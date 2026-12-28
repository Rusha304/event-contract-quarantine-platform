from __future__ import annotations

import os

# Prefer testcontainers when USE_TESTCONTAINERS=1 (CI sets this).
_use_testcontainers = os.environ.get("USE_TESTCONTAINERS", "").lower() in {"1", "true", "yes"}


if _use_testcontainers:
    try:
        from testcontainers.postgres import PostgresContainer
        from testcontainers.redis import RedisContainer

        _pg = PostgresContainer("postgres:16-alpine")
        _pg.start()
        _redis = RedisContainer("redis:7-alpine")
        _redis.start()

        # Convert sync URL to asyncpg for SQLAlchemy async engine.
        sync_url = _pg.get_connection_url()
        async_url = sync_url.replace("postgresql+psycopg2://", "postgresql+asyncpg://").replace(
            "postgresql://", "postgresql+asyncpg://"
        )
        os.environ["DATABASE_URL"] = async_url
        os.environ["REDIS_URL"] = (
            f"redis://{_redis.get_container_host_ip()}:{_redis.get_exposed_port(6379)}/0"
        )
        _TESTCONTAINERS_STARTED = True
    except Exception:
        _TESTCONTAINERS_STARTED = False
        os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./tests_event_guardian.db")
else:
    _TESTCONTAINERS_STARTED = False
    os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./tests_event_guardian.db")

os.environ["APP_ENV"] = "test"
os.environ.setdefault("REPORTS_DIR", "tests_reports")
os.environ.setdefault("AWS_ENABLED", "true")
os.environ.setdefault("AWS_LOCALSTACK", "true")
os.environ.setdefault("AWS_ENDPOINT_URL", "http://localhost:4566")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")

import pytest
from event_guardian.cli import seed_data
from event_guardian.main import app
from event_guardian.storage.database import AsyncSessionLocal, engine
from event_guardian.storage.models import Base
from event_guardian.streaming import publisher as publisher_module
from httpx import ASGITransport, AsyncClient

from scripts.generate_sample_data import main as generate_sample_data


def pytest_sessionfinish(session, exitstatus) -> None:  # noqa: ARG001
    if globals().get("_TESTCONTAINERS_STARTED"):
        try:
            _redis.stop()
            _pg.stop()
        except Exception:
            pass


@pytest.fixture(autouse=True)
async def reset_db():
    generate_sample_data()
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    yield


class FakeKafka:
    """Stands in for AIOKafkaProducer. Set ``down = True`` to simulate an outage."""

    def __init__(self) -> None:
        self.down = False
        self.sent: list[tuple[str, bytes, list | None]] = []

    def __call__(self, **_kwargs):
        return self

    async def start(self) -> None:
        if self.down:
            raise ConnectionError("broker unavailable")

    async def stop(self) -> None:
        pass

    async def send_and_wait(self, topic, value, headers=None) -> None:
        self.sent.append((topic, value, headers))

    def topic(self, name: str) -> list[tuple[str, bytes, list | None]]:
        return [message for message in self.sent if message[0] == name]


@pytest.fixture(autouse=True)
def kafka(monkeypatch):
    fake = FakeKafka()
    monkeypatch.setattr(publisher_module, "AIOKafkaProducer", fake)
    return fake


@pytest.fixture
async def session():
    async with AsyncSessionLocal() as session:
        yield session


@pytest.fixture
async def seeded_session(session):
    await seed_data()
    yield session


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
