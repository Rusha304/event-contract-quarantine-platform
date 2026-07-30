from __future__ import annotations

import logging
from typing import Any

import redis.asyncio as aioredis

from event_guardian.config import get_settings

logger = logging.getLogger(__name__)

_client: aioredis.Redis | None = None


async def get_redis_client() -> aioredis.Redis:
    global _client
    if _client is None:
        settings = get_settings()
        _client = aioredis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=2.0,
            retry_on_timeout=True,
        )
    return _client


def set_redis_client(client: aioredis.Redis) -> None:
    """Allow injection of a custom client (e.g. fakeredis in tests)."""
    global _client
    _client = client


async def close_redis_client() -> None:
    global _client
    if _client is not None:
        await _client.close()
        _client = None


async def redis_set_safe(key: str, ttl_seconds: int, value: str) -> bool:
    """SET key value EX ttl, swallowing connection errors so callers degrade gracefully."""
    try:
        client = await get_redis_client()
        await client.set(key, value, ex=ttl_seconds)
        return True
    except (aioredis.ConnectionError, aioredis.TimeoutError, OSError):
        logger.warning("Redis unavailable for SET %s – falling back to DB dedup", key)
        return False


async def redis_get_safe(key: str) -> str | None:
    """GET that returns None on connection errors instead of raising."""
    try:
        client = await get_redis_client()
        return await client.get(key)
    except (aioredis.ConnectionError, aioredis.TimeoutError, OSError):
        logger.warning("Redis unavailable for GET %s – falling back to DB dedup", key)
        return None
