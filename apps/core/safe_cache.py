"""Cache access that degrades instead of failing when Redis is unavailable.

Redis is an optimisation and a coordination aid, never the source of truth
(ADR-0002, ADR-0006): if it is down, reads fall back to PostgreSQL and the
database constraints keep the data correct.
"""

import logging
from typing import Any

from django.core.cache import cache

logger = logging.getLogger(__name__)


def get(key: str) -> Any:
    try:
        return cache.get(key)
    except Exception:
        logger.warning("cache get failed for %s", key, exc_info=True)
        return None


def set(key: str, value: Any, timeout: int) -> None:  # noqa: A001 - mirrors the cache API
    try:
        cache.set(key, value, timeout=timeout)
    except Exception:
        logger.warning("cache set failed for %s", key, exc_info=True)


def add(key: str, value: Any, timeout: int, *, default_on_error: bool) -> bool:
    try:
        return cache.add(key, value, timeout=timeout)
    except Exception:
        logger.warning("cache add failed for %s", key, exc_info=True)
        return default_on_error


def delete(key: str) -> None:
    try:
        cache.delete(key)
    except Exception:
        logger.warning("cache delete failed for %s", key, exc_info=True)


def delete_many(keys: list[str]) -> None:
    try:
        cache.delete_many(keys)
    except Exception:
        logger.warning("cache delete_many failed (%d keys)", len(keys), exc_info=True)
