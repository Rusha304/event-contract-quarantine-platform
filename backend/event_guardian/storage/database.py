from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from event_guardian.config import get_settings
from event_guardian.storage.models import Base

settings = get_settings()
# Each test runs in its own event loop, and asyncpg connections cannot move between
# loops, so tests must not reuse pooled connections.
engine: AsyncEngine = create_async_engine(
    settings.database_url,
    future=True,
    echo=False,
    **({"poolclass": NullPool} if settings.app_env == "test" else {}),
)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
