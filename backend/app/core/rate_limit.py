"""Sliding-window rate limiter with Redis support and safe in-memory fallback."""

import threading
import time
from collections import defaultdict, deque

from redis import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings


class RateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._redis_client: Redis | None = None
        self._redis_checked = False

    def _get_redis(self) -> Redis | None:
        if self._redis_checked:
            return self._redis_client
        self._redis_checked = True
        settings = get_settings()
        if not settings.REDIS_URL:
            return None
        try:
            client = Redis.from_url(settings.REDIS_URL, socket_connect_timeout=0.3, socket_timeout=0.3)
            client.ping()
            self._redis_client = client
        except RedisError:
            self._redis_client = None
        return self._redis_client

    def allow(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        client = self._get_redis()
        if client is not None:
            try:
                now_ms = int(time.time() * 1000)
                window_start = now_ms - (window_seconds * 1000)
                redis_key = f"rl:{key}"
                pipe = client.pipeline()
                pipe.zremrangebyscore(redis_key, 0, window_start)
                pipe.zadd(redis_key, {f"{now_ms}:{time.monotonic_ns()}": now_ms})
                pipe.zcard(redis_key)
                pipe.expire(redis_key, window_seconds)
                _, _, count, _ = pipe.execute()
                remaining = max(0, limit - int(count))
                return int(count) <= limit, remaining
            except RedisError:
                pass

        now = time.monotonic()
        with self._lock:
            bucket = self._buckets[key]
            cutoff = now - window_seconds
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                return False, 0
            bucket.append(now)
            return True, max(0, limit - len(bucket))

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = RateLimiter()
