"""Cached, serialized statistics (ADR-0006, ADR-0011, ADR-0014).

Values are cached already serialized (JSON primitives, decimals as strings), so
what Redis holds is exactly what the API returns.
"""

import hashlib
from collections.abc import Callable, Iterable

from apps.core import safe_cache

from . import selectors
from .serializers import ProgressPointSerializer, RecordSerializer, WeeklyStatSerializer

STATS_TTL = 60 * 60  # Safety net only: correctness comes from explicit invalidation.
DEFAULT_WEEKS = 8
MAX_WEEKS = 52


def weekly_key(user_id: int, weeks: int) -> str:
    return f"stats:weekly:{user_id}:{weeks}"


def records_key(user_id: int) -> str:
    return f"stats:records:{user_id}"


def progress_key(user_id: int, exercise: str) -> str:
    # Hash: exercise names are user input and must not shape the key.
    digest = hashlib.sha256(" ".join(exercise.lower().split()).encode()).hexdigest()[:24]
    return f"stats:progress:{user_id}:{digest}"


def compute_weekly(user, weeks: int) -> list[dict]:
    rows = selectors.weekly_stats(user, weeks=weeks)
    return [dict(row) for row in WeeklyStatSerializer(rows, many=True).data]


def compute_records(user) -> list[dict]:
    rows = selectors.personal_records(user)
    return [dict(row) for row in RecordSerializer(rows, many=True).data]


def compute_progress(user, exercise: str) -> list[dict]:
    rows = selectors.exercise_progress(user, exercise=exercise)
    return [dict(row) for row in ProgressPointSerializer(rows, many=True).data]


def get_or_compute(key: str, compute: Callable[[], list[dict]]) -> tuple[list[dict], bool]:
    """Cache-aside read. Returns (value, cache_hit)."""
    cached = safe_cache.get(key)
    if cached is not None:
        return cached, True
    value = compute()
    safe_cache.set(key, value, STATS_TTL)
    return value, False


def invalidate_user_stats(user_id: int, exercises: Iterable[str] = ()) -> None:
    """Explicitly drop every cached view a workout write can change."""
    keys = [weekly_key(user_id, weeks) for weeks in range(1, MAX_WEEKS + 1)]
    keys.append(records_key(user_id))
    keys += [progress_key(user_id, name) for name in set(exercises)]
    safe_cache.delete_many(keys)
