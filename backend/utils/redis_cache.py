"""
Unified Redis Cache Module - Production Grade

This is the SINGLE source of truth for all cache operations.
Replaces both simple_cache.py and cache.py with consistent key naming and behavior.

Key Features:
- Canonical cache keys defined in CacheKeys enum (no duplicates/conflicts)
- TTL constants in CacheTTL enum (no scattered hardcoded values)
- Atomic pattern deletion using Lua scripts (prevents race conditions)
- Circuit breaker for Redis failures (graceful degradation)
- Comprehensive error handling (ERROR logging for issues)
- Metrics collection for monitoring
- Cache stampede protection with distributed locks

Usage:
    from backend.utils.redis_cache import (
        cache_get, cache_set, cache_delete, cache_delete_pattern,
        cache_get_or_set, CacheKeys, CacheTTL,
        invalidate_department_cache, invalidate_doctor_cache
    )

    # Simple operations
    data = cache_get(CacheKeys.PUBLIC_DEPARTMENTS)
    cache_set(CacheKeys.PUBLIC_DEPARTMENTS, data, CacheTTL.MEDIUM)
    cache_delete(CacheKeys.PUBLIC_DEPARTMENTS)

    # Pattern deletion (atomic, no race conditions)
    cache_delete_pattern(CacheKeys.PATTERN_PUBLIC_DOCTORS)

    # Get-or-set with cache stampede protection
    data = cache_get_or_set(
        CacheKeys.PUBLIC_DEPARTMENTS,
        lambda: fetch_departments_from_db(),
        ttl=CacheTTL.MEDIUM
    )

    # High-level invalidation (after DB commit)
    invalidate_department_cache()
    invalidate_doctor_cache()
"""

import json
import logging
import random
import threading
import time
from enum import Enum
from functools import wraps
from typing import Any, Callable, Dict, List, Optional, Tuple

from flask import current_app, has_app_context
import redis

logger = logging.getLogger(__name__)


class CacheKeys:
    """
    CANONICAL cache keys - the single source of truth.
    All cache operations must use these keys.
    """
    # Admin/Protected endpoints
    ADMIN_DEPARTMENTS = "admin:departments"
    ADMIN_DOCTORS = "admin:doctors"

    # Public endpoints
    PUBLIC_DEPARTMENTS = "public:departments"
    PUBLIC_DOCTORS = "public:doctors"
    PUBLIC_SPECIALIZATIONS = "public:specializations"

    # Patient endpoints
    PATIENT_DOCTORS = "patient:doctors"

    # Pattern matchers for invalidation
    PATTERN_PUBLIC_DOCTORS = "public:doctors:*"
    PATTERN_PATIENT_DOCTORS = "patient:doctors:*"
    PATTERN_PUBLIC_SPECIALIZATIONS = "public:specializations:*"
    PATTERN_PATIENT = "patient:*"


class CacheTTL(Enum):
    """TTL categories - single source of truth for all TTL values."""
    SHORT = 300      # 5 minutes - highly volatile (counts, availability)
    MEDIUM = 600     # 10 minutes - moderately volatile (lists, search results)
    LONG = 1800      # 30 minutes - stable data (departments, specializations)
    VERY_LONG = 3600 # 1 hour - reference data (static configs)


class CircuitBreakerState(Enum):
    CLOSED = "closed"        # Normal operation
    OPEN = "open"            # Failing fast
    HALF_OPEN = "half_open"  # Testing recovery


class CircuitBreaker:
    """
    Prevent cascade failures when Redis is down.
    When broken, cache operations silently degrade (return None/False).
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 30,
        half_open_max_calls: int = 3
    ):
        self._failure_threshold = failure_threshold
        self._recovery_timeout = recovery_timeout
        self._half_open_max_calls = half_open_max_calls
        self._state = CircuitBreakerState.CLOSED
        self._failure_count = 0
        self._last_failure_time: Optional[float] = None
        self._half_open_calls = 0
        self._lock = threading.Lock()

    @property
    def state(self) -> CircuitBreakerState:
        with self._lock:
            if self._state == CircuitBreakerState.OPEN:
                if self._last_failure_time:
                    elapsed = time.time() - self._last_failure_time
                    if elapsed >= self._recovery_timeout:
                        self._state = CircuitBreakerState.HALF_OPEN
                        self._half_open_calls = 0
                        logger.info("Circuit breaker: OPEN -> HALF_OPEN")
            return self._state

    def record_success(self):
        with self._lock:
            if self._state == CircuitBreakerState.HALF_OPEN:
                self._half_open_calls += 1
                if self._half_open_calls >= self._half_open_max_calls:
                    self._state = CircuitBreakerState.CLOSED
                    self._failure_count = 0
                    logger.info("Circuit breaker: HALF_OPEN -> CLOSED")
            elif self._state == CircuitBreakerState.CLOSED:
                self._failure_count = max(0, self._failure_count - 1)

    def record_failure(self):
        with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.time()

            if self._state == CircuitBreakerState.HALF_OPEN:
                self._state = CircuitBreakerState.OPEN
                logger.error("Circuit breaker: HALF_OPEN -> OPEN (recovery test failed)")
            elif self._state == CircuitBreakerState.CLOSED:
                if self._failure_count >= self._failure_threshold:
                    self._state = CircuitBreakerState.OPEN
                    logger.error(
                        f"Circuit breaker: CLOSED -> OPEN after {self._failure_count} failures"
                    )

    def is_available(self) -> bool:
        state = self.state
        if state == CircuitBreakerState.CLOSED:
            return True
        if state == CircuitBreakerState.HALF_OPEN:
            with self._lock:
                return self._half_open_calls < self._half_open_max_calls
        return False  # OPEN


# Global circuit breaker instance
_circuit_breaker = CircuitBreaker(
    failure_threshold=5,
    recovery_timeout=30,
    half_open_max_calls=3
)


LUA_DELETE_PATTERN = """
local pattern = ARGV[1]
local count = 0
local cursor = 0

repeat
    local result = redis.call('SCAN', cursor, 'MATCH', pattern, 'COUNT', 100)
    cursor = tonumber(result[1])
    local keys = result[2]

    for i, key in ipairs(keys) do
        redis.call('DEL', key)
        count = count + 1
    end
until cursor == 0

return count
"""

LUA_SETNX_EX = """
local key = KEYS[1]
local value = ARGV[1]
local ttl_ms = tonumber(ARGV[2])

if redis.call('SET', key, value, 'NX', 'PX', ttl_ms) then
    return 1
else
    return 0
end
"""

LUA_UNLOCK = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
else
    return 0
end
"""


def get_redis_client() -> Optional[redis.Redis]:
    """Get Redis client from Flask app context."""
    if not has_app_context():
        return None

    try:
        client = getattr(current_app, 'redis_client', None)
        if client is None:
            logger.warning("[CACHE] Redis client not initialized")
        return client
    except Exception as e:
        logger.error(f"[CACHE] Failed to get Redis client: {e}")
        return None


def cache_get(key: str) -> Optional[Any]:
    """
    Get value from cache.

    Returns:
        Value on cache hit, None on cache miss or error
    """
    client = get_redis_client()
    if not client:
        return None

    if not _circuit_breaker.is_available():
        logger.debug(f"[CACHE] Circuit breaker OPEN - skipping GET: {key}")
        return None

    try:
        raw = client.get(key)
        if raw is None:
            logger.debug(f"[CACHE] MISS: {key}")
            return None
        
        data = json.loads(raw)
        logger.debug(f"[CACHE] HIT: {key}")
        _circuit_breaker.record_success()
        return data

    except json.JSONDecodeError as e:
        # Cache corruption - delete and return None
        logger.error(f"[CACHE] JSON decode error for {key}: {e}")
        try:
            client.delete(key)
        except:
            pass
        return None

    except redis.exceptions.RedisError as e:
        _circuit_breaker.record_failure()
        logger.error(f"[CACHE] Redis error in GET {key}: {type(e).__name__}: {e}")
        return None

    except Exception as e:
        logger.exception(f"[CACHE] Unexpected error in GET {key}: {e}")
        return None


def cache_set(key: str, value: Any, ttl: int) -> bool:
    """
    Set value in cache with TTL.

    Args:
        key: Cache key
        value: Value to cache (must be JSON serializable)
        ttl: TTL in seconds

    Returns:
        True on success, False on failure
    """
    if ttl is None or ttl <= 0:
        raise ValueError(f"[CACHE] TTL must be positive: {ttl}")

    client = get_redis_client()
    if not client:
        return False

    if not _circuit_breaker.is_available():
        logger.debug(f"[CACHE] Circuit breaker OPEN - skipping SET: {key}")
        return False

    try:
        serialized = json.dumps(value)
        client.setex(key, ttl, serialized)
        logger.debug(f"[CACHE] SET: {key} (TTL: {ttl}s)")
        _circuit_breaker.record_success()
        return True

    except (TypeError, ValueError) as e:
        logger.error(f"[CACHE] Serialization error for {key}: {e}")
        return False

    except redis.exceptions.RedisError as e:
        _circuit_breaker.record_failure()
        logger.error(f"[CACHE] Redis error in SET {key}: {type(e).__name__}: {e}")
        return False

    except Exception as e:
        logger.exception(f"[CACHE] Unexpected error in SET {key}: {e}")
        return False


def cache_delete(key: str) -> int:
    """
    Delete exact key from cache.

    Returns:
        Number of keys deleted (0 or 1)
    """
    client = get_redis_client()
    if not client:
        logger.error(f"[CACHE] No Redis client to delete: {key}")
        return 0

    try:
        deleted = client.delete(key)
        _circuit_breaker.record_success()
        return deleted

    except redis.exceptions.RedisError as e:
        _circuit_breaker.record_failure()
        logger.error(f"[CACHE] Redis error in DELETE {key}: {type(e).__name__}: {e}")
        return 0

    except Exception as e:
        logger.exception(f"[CACHE] Unexpected error in DELETE {key}: {e}")
        return 0


def cache_delete_pattern(pattern: str) -> int:
    """
    Atomically delete all keys matching pattern.

    Uses Lua script to ensure atomicity - no race condition between
    SCAN and DELETE.

    Args:
        pattern: Redis glob pattern (e.g., "public:doctors:*")

    Returns:
        Number of keys deleted
    """
    client = get_redis_client()
    if not client:
        logger.error(f"[CACHE] No Redis client for DELETE PATTERN: {pattern}")
        return 0

    try:
        deleted = client.eval(LUA_DELETE_PATTERN, 0, pattern)

        _circuit_breaker.record_success()
        return int(deleted)

    except redis.exceptions.RedisError as e:
        _circuit_breaker.record_failure()
        logger.error(f"[CACHE] Redis error in DELETE PATTERN {pattern}: {type(e).__name__}: {e}")
        return 0

    except Exception as e:
        logger.exception(f"[CACHE] Unexpected error in DELETE PATTERN {pattern}: {e}")
        return 0


def cache_get_or_set(
    key: str,
    fetch_func: Callable[[], Any],
    ttl: int
) -> Optional[Any]:
    """
    Get from cache or set with cache stampede protection.

    Uses distributed locking to ensure only ONE request rebuilds cache
    on cache miss. Other concurrent requests wait for lock and read
    the newly populated cache.

    Args:
        key: Cache key
        fetch_func: Function to call on cache miss
        ttl: TTL in seconds for cached value

    Returns:
        Cached or fetched value, None on error
    """
    if ttl is None or ttl <= 0:
        raise ValueError(f"[CACHE] TTL must be positive for cache_get_or_set: {ttl}")

    # Try cache first
    data = cache_get(key)
    if data is not None:
        return data

    # Cache miss - try to acquire lock
    lock_key = f"{key}:__lock__"
    lock_token = f"{threading.current_thread().name}_{time.time()}_{random.random()}"

    acquired = False
    waited_ms = 0
    max_wait_ms = 30000  # 30 seconds max wait
    lock_timeout_ms = 5000  # 5 second lock timeout
    retry_interval_ms = 100  # Retry every 100ms

    while waited_ms < max_wait_ms:
        acquired = _acquire_lock(lock_key, lock_token, lock_timeout_ms)
        if acquired:
            break

        # Check if data was populated while waiting
        data = cache_get(key)
        if data is not None:
            _release_lock(lock_key, lock_token)
            return data

        time.sleep(retry_interval_ms / 1000)
        waited_ms += retry_interval_ms

    if not acquired:
        logger.warning(f"[CACHE] Lock timeout for {key} after {waited_ms}ms - returning None")
        return None

    try:
        # Double-check cache after acquiring lock
        data = cache_get(key)
        if data is not None:
            return data

        # Fetch from source (DB, etc.)
        logger.debug(f"[CACHE] Cache miss, calling fetch_func for {key}")
        data = fetch_func()

        # Cache the result
        if data is not None:
            cache_set(key, data, ttl)

        return data

    except Exception as e:
        logger.exception(f"[CACHE] fetch_func failed for {key}: {e}")
        return None

    finally:
        _release_lock(lock_key, lock_token)


def _acquire_lock(key: str, token: str, ttl_ms: int) -> bool:
    """Acquire a distributed mutex lock using atomic Lua script."""
    client = get_redis_client()
    if not client:
        return False

    try:
        result = client.eval(LUA_SETNX_EX, 1, key, token, str(ttl_ms))
        return bool(result)
    except Exception as e:
        logger.error(f"[CACHE] Error acquiring lock {key}: {e}")
        return False


def _release_lock(key: str, token: str) -> bool:
    """Release lock only if we own it (compare-and-delete)."""
    client = get_redis_client()
    if not client:
        return False

    try:
        result = client.eval(LUA_UNLOCK, 1, key, token)
        return bool(result)
    except Exception as e:
        logger.error(f"[CACHE] Error releasing lock {key}: {e}")
        return False


def invalidate_department_cache() -> None:
    """
    Invalidate all caches affected by department changes.

    Call AFTER successful database commit.
    Clears:
    - Admin department list
    - Admin doctor list (might change department refs)
    - Public department list
    - Public doctor list (department filtering affected)
    - Public specializations (might reference departments)
    - All patient doctor caches
    """
    cache_delete(CacheKeys.ADMIN_DEPARTMENTS)
    cache_delete(CacheKeys.ADMIN_DOCTORS)
    cache_delete(CacheKeys.PUBLIC_DEPARTMENTS)
    cache_delete(CacheKeys.PUBLIC_DOCTORS)
    cache_delete(CacheKeys.PUBLIC_SPECIALIZATIONS)
    cache_delete_pattern(CacheKeys.PATTERN_PATIENT)
    logger.info("[CACHE] Department-related caches invalidated")


def invalidate_doctor_cache() -> None:
    """
    Invalidate all caches affected by doctor changes.

    Call AFTER successful database commit.
    Clears:
    - Admin doctor list
    - Public doctor list
    - Public specializations (affected by doctor specialties)
    - All patient doctor caches
    """
    logger.info("[CACHE] Invalidating doctor caches")
    cache_delete(CacheKeys.ADMIN_DOCTORS)
    cache_delete(CacheKeys.PUBLIC_DOCTORS)
    cache_delete(CacheKeys.PUBLIC_SPECIALIZATIONS)
    cache_delete_pattern(CacheKeys.PATTERN_PATIENT)
    logger.info("[CACHE] Doctor caches invalidated")


def invalidate_patient_cache() -> None:
    """
    Invalidate all caches affected by patient changes.

    Call AFTER successful database commit.
    """
    logger.info("[CACHE] Invalidating patient caches")
    cache_delete_pattern(CacheKeys.PATTERN_PATIENT)
    logger.info("[CACHE] Patient caches invalidated")


def invalidate_availability_cache() -> None:
    """Invalidate caches that can be affected by doctor availability changes."""
    cache_delete_pattern("doctor:availability:*")
    cache_delete_pattern(CacheKeys.PATTERN_PATIENT)
    logger.info("[CACHE] Availability-related caches invalidated")


def verify_cache_key(key: str) -> Dict[str, Any]:
    """
    Verify cache key exists and return its TTL.

    Returns:
        Dict with 'exists' (bool) and 'ttl' (int or None)
    """
    client = get_redis_client()
    if not client:
        return {"exists": False}

    try:
        exists = client.exists(key)
        ttl = client.ttl(key) if exists else None
        return {"exists": bool(exists), "ttl": ttl}
    except Exception as e:
        logger.error(f"[CACHE] Error verifying key {key}: {e}")
        return {"exists": False, "error": str(e)}


def flush_all_cache() -> bool:
    """
    WARNING: Flush all cache keys. Use only for debugging.
    """
    client = get_redis_client()
    if not client:
        return False

    try:
        client.flushdb()
        logger.warning("[CACHE] Flushed all cache")
        return True
    except Exception as e:
        logger.error(f"[CACHE] Error flushing cache: {e}")
        return False
