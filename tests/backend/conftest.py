from __future__ import annotations

import os

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./tests_event_guardian.db")
os.environ.setdefault("REPORTS_DIR", "tests_reports")
os.environ.setdefault("AWS_ENABLED", "true")
os.environ.setdefault("AWS_LOCALSTACK", "true")
os.environ.setdefault("AWS_ENDPOINT_URL", "http://localhost:4566")

import pytest
from event_guardian.cli import seed_data
from event_guardian.main import app
from event_guardian.storage.database import AsyncSessionLocal, engine
from event_guardian.storage.models import Base
from httpx import ASGITransport, AsyncClient

from scripts.generate_sample_data import main as generate_sample_data


@pytest.fixture(autouse=True)
async def reset_db():
    generate_sample_data()
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    yield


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
