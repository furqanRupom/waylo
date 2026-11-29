"""
Redis Client Configuration

This module provides Redis client configuration and utilities for
job monitoring, caching, and session management.
"""

import logging
from typing import Any

import redis
from redis.exceptions import RedisError
from redis.typing import EncodableT, FieldT

from app.core.config import settings

logger = logging.getLogger(__name__)


def decode_value(value: bytes | str | None) -> str | None:
    """Convert Redis bytes responses into strings."""
    if value is None:
        return None

    if isinstance(value, bytes):
        return value.decode("utf-8")

    return value


def decode_list(values: list[bytes | str]) -> list[str]:
    """Convert Redis list responses into strings."""
    return [
        value.decode("utf-8") if isinstance(value, bytes) else value for value in values
    ]


def decode_mapping(
    mapping: dict[bytes | str, bytes | str],
) -> dict[str, str]:
    """Convert Redis hash responses into string mappings."""
    return {
        key.decode("utf-8") if isinstance(key, bytes) else key: value.decode("utf-8")
        if isinstance(value, bytes)
        else value
        for key, value in mapping.items()
    }


class RedisClient:
    """Redis client wrapper with connection management."""

    def __init__(self, url: str | None = None) -> None:
        self.url = url or settings.REDIS_URL
        self._client: redis.Redis | None = None

    @property
    def client(self) -> redis.Redis:
        """Get Redis client instance."""
        if self._client is None:
            client = redis.from_url(
                self.url,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
                retry_on_timeout=True,
                health_check_interval=30,
            )

            try:
                client.ping()
                self._client = client
                logger.info("Redis client connected successfully")
            except RedisError:
                client.close()
                logger.exception("Failed to connect to Redis")
                raise

        return self._client

    def get(self, key: str) -> str | None:
        """Get value by key."""
        try:
            return decode_value(self.client.get(key))
        except RedisError:
            logger.exception("Redis GET error for key %s", key)
            return None

    def set(
        self,
        key: str,
        value: Any,
        ex: int | None = None,
    ) -> bool:
        """Set key-value pair with optional expiration."""
        try:
            return bool(self.client.set(key, value, ex=ex))
        except RedisError:
            logger.exception("Redis SET error for key %s", key)
            return False

    def delete(self, key: str) -> bool:
        """Delete key."""
        try:
            return bool(self.client.delete(key))
        except RedisError:
            logger.exception("Redis DELETE error for key %s", key)
            return False

    def exists(self, key: str) -> bool:
        """Check if key exists."""
        try:
            return bool(self.client.exists(key))
        except RedisError:
            logger.exception("Redis EXISTS error for key %s", key)
            return False

    def lpush(self, key: str, *values: str) -> int | None:
        """Push values to the left of a list."""
        try:
            return self.client.lpush(key, *values)
        except RedisError:
            logger.exception("Redis LPUSH error for key %s", key)
            return None

    def lrange(
        self,
        key: str,
        start: int = 0,
        end: int = -1,
    ) -> list[str]:
        """Get range of elements from a list."""
        try:
            return decode_list(self.client.lrange(key, start, end))
        except RedisError:
            logger.exception("Redis LRANGE error for key %s", key)
            return []

    def ltrim(self, key: str, start: int, end: int) -> bool:
        """Trim list to specified range."""
        try:
            return bool(self.client.ltrim(key, start, end))
        except RedisError:
            logger.exception("Redis LTRIM error for key %s", key)
            return False

    def llen(self, key: str) -> int:
        """Get length of a list."""
        try:
            return self.client.llen(key)
        except RedisError:
            logger.exception("Redis LLEN error for key %s", key)
            return 0

    def expire(self, key: str, seconds: int) -> bool:
        """Set expiration time for a key."""
        try:
            return bool(self.client.expire(key, seconds))
        except RedisError:
            logger.exception("Redis EXPIRE error for key %s", key)
            return False

    def hset(self, name: str, mapping: dict[FieldT, EncodableT]) -> int:
        """Set hash fields."""
        try:
            #  mapping=dict[str, str](mapping),
            return self.client.hset(name, mapping=mapping)
        except RedisError:
            logger.exception("Redis HSET error for hash %s", name)
            return 0

    def hget(self, name: str, key: str) -> str | None:
        """Get hash field value."""
        try:
            return decode_value(self.client.hget(name, key))
        except RedisError:
            logger.exception("Redis HGET error for hash %s, key %s", name, key)
            return None

    def hgetall(self, name: str) -> dict[str, str]:
        """Get all hash fields and values."""
        try:
            return decode_mapping(self.client.hgetall(name))
        except RedisError:
            logger.exception("Redis HGETALL error for hash %s", name)
            return {}

    def hdel(self, name: str, *keys: str) -> int:
        """Delete hash fields."""
        try:
            return self.client.hdel(name, *keys)
        except RedisError:
            logger.exception("Redis HDEL error for hash %s", name)
            return 0

    def incr(self, key: str, amount: int = 1) -> int | None:
        """Increment key value."""
        try:
            return self.client.incr(key, amount)
        except RedisError:
            logger.exception("Redis INCR error for key %s", key)
            return None

    def incrby(self, key: str, amount: int) -> int | None:
        """Increment key value by amount."""
        try:
            return self.client.incrby(key, amount)
        except RedisError:
            logger.exception("Redis INCRBY error for key %s", key)
            return None

    def decr(self, key: str, amount: int = 1) -> int | None:
        """Decrement key value."""
        try:
            return self.client.decr(key, amount)
        except RedisError:
            logger.exception("Redis DECR error for key %s", key)
            return None

    def ping(self) -> bool:
        """Test Redis connection."""
        try:
            return bool(self.client.ping())
        except RedisError:
            logger.exception("Redis PING error")
            return False

    def flushdb(self) -> bool:
        """Flush current database."""
        try:
            return bool(self.client.flushdb())
        except RedisError:
            logger.exception("Redis FLUSHDB error")
            return False

    def close(self) -> None:
        """Close Redis connection."""
        if self._client is not None:
            try:
                self._client.close()
                logger.info("Redis client connection closed")
            except RedisError:
                logger.exception("Error closing Redis connection")
            finally:
                self._client = None


# Global Redis client instance
redis_client = RedisClient()
