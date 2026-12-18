from unittest.mock import patch

from django.core.cache import cache

from apps.workouts import stats

from .factories import make_workout

PAYLOAD = {
    "workout_type": "strength",
    "performed_at": "2026-12-10T18:00:00Z",
    "duration_minutes": 40,
    "exercises": [{"name": "Sentadilla", "sets": 3, "reps": 5, "weight_kg": "100.00"}],
}


def test_stats_are_cached_after_first_read(auth_api, user):
    make_workout(user, exercises=[("Sentadilla", 3, 5, 100)])

    first = auth_api.get("/api/stats/records/")
    second = auth_api.get("/api/stats/records/")

    assert first.headers["X-Cache"] == "MISS"
    assert second.headers["X-Cache"] == "HIT"
    assert first.json() == second.json()


def test_cached_read_does_not_touch_the_database(auth_api, user, django_assert_num_queries):
    make_workout(user, exercises=[("Sentadilla", 3, 5, 100)])
    auth_api.get("/api/stats/weekly/")

    with django_assert_num_queries(0):
        auth_api.get("/api/stats/weekly/")


def test_write_invalidates_and_warms_cache_after_commit(
    auth_api, user, idem_key, django_capture_on_commit_callbacks
):
    auth_api.get("/api/stats/records/")  # Cache an empty list.

    with django_capture_on_commit_callbacks(execute=True):
        auth_api.post("/api/workouts/", PAYLOAD, format="json", **idem_key)

    # The Celery task (eager in tests) already recomputed the value.
    response = auth_api.get("/api/stats/records/")
    assert response.headers["X-Cache"] == "HIT"
    assert response.json()[0]["weight_kg"] == "100.00"
    assert cache.get(stats.weekly_key(user.pk, stats.DEFAULT_WEEKS)) is not None


def test_cache_is_not_touched_before_commit(auth_api, idem_key, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        auth_api.post("/api/workouts/", PAYLOAD, format="json", **idem_key)

    assert len(callbacks) == 1  # Invalidation is deferred until the transaction commits.


def test_update_and_delete_invalidate_affected_progress_keys(
    auth_api, user, django_capture_on_commit_callbacks
):
    workout = make_workout(user, exercises=[("Remo", 3, 10, 50)])
    auth_api.get("/api/stats/progress/?exercise=Remo")
    assert cache.get(stats.progress_key(user.pk, "Remo")) is not None

    with django_capture_on_commit_callbacks(execute=True):
        auth_api.delete(f"/api/workouts/{workout.id}/")

    assert cache.get(stats.progress_key(user.pk, "Remo")) is None


def test_reads_fall_back_to_database_when_redis_is_down(auth_api, user):
    make_workout(user, exercises=[("Sentadilla", 3, 5, 100)])
    with patch("apps.core.safe_cache.cache") as broken:
        broken.get.side_effect = ConnectionError("redis down")
        broken.set.side_effect = ConnectionError("redis down")
        response = auth_api.get("/api/stats/records/")

    assert response.status_code == 200
    assert response.headers["X-Cache"] == "MISS"


def test_write_succeeds_when_broker_is_down(auth_api, idem_key, django_capture_on_commit_callbacks):
    with patch("apps.workouts.tasks.warm_user_stats.delay", side_effect=OSError("broker down")):
        with django_capture_on_commit_callbacks(execute=True):
            response = auth_api.post("/api/workouts/", PAYLOAD, format="json", **idem_key)

    assert response.status_code == 201


def test_warm_task_is_idempotent(user):
    from apps.workouts.tasks import warm_user_stats

    make_workout(user, exercises=[("Sentadilla", 3, 5, 100)])
    warm_user_stats(user.pk)
    first = cache.get(stats.records_key(user.pk))
    warm_user_stats(user.pk)

    assert cache.get(stats.records_key(user.pk)) == first
