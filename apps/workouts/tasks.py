import logging

from celery import shared_task
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import OperationalError
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import TimeoutError as RedisTimeoutError

from . import stats

logger = logging.getLogger(__name__)

TRANSIENT_ERRORS = (OperationalError, RedisConnectionError, RedisTimeoutError)


@shared_task(
    autoretry_for=TRANSIENT_ERRORS,
    retry_backoff=True,  # 1s, 2s, 4s, 8s...
    retry_backoff_max=60,
    retry_jitter=True,  # Spread retries: avoids a thundering herd after an outage.
    max_retries=5,
)
def warm_user_stats(user_id: int) -> None:
    """Recompute and cache a user's default stats after a write (ADR-0014).

    Idempotent: it rebuilds the values from the database and overwrites the
    keys, so at-least-once delivery yields the same final state. It uses the raw
    cache (not safe_cache) on purpose: a Redis error must raise so that Celery's
    autoretry kicks in instead of silently skipping the warm-up.
    """
    user = get_user_model().objects.filter(pk=user_id).first()
    if user is None:
        return
    cache.set(
        stats.weekly_key(user_id, stats.DEFAULT_WEEKS),
        stats.compute_weekly(user, stats.DEFAULT_WEEKS),
        timeout=stats.STATS_TTL,
    )
    cache.set(stats.records_key(user_id), stats.compute_records(user), timeout=stats.STATS_TTL)
    logger.info("warmed stats cache for user %s", user_id)


def on_workouts_changed(user_id: int, exercises: set[str]) -> None:
    """Run after commit: invalidate, then warm in the background."""
    stats.invalidate_user_stats(user_id, exercises)
    try:
        warm_user_stats.delay(user_id)
    except Exception:
        # Broker down: the next read computes the value (cache-aside). Correctness
        # never depends on Celery, only latency does.
        logger.warning("could not enqueue warm_user_stats for %s", user_id, exc_info=True)
