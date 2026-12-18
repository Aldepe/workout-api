import uuid
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pytest
from django.core.cache import cache
from django.db import connection
from rest_framework.test import APIClient

from apps.workouts.models import Workout

PAYLOAD = {
    "workout_type": "strength",
    "performed_at": "2026-12-10T18:00:00Z",
    "duration_minutes": 40,
    "exercises": [{"name": "Sentadilla", "sets": 3, "reps": 5, "weight_kg": "100.00"}],
}


def post(client, key, payload=PAYLOAD):
    return client.post("/api/workouts/", payload, format="json", HTTP_IDEMPOTENCY_KEY=str(key))


def test_missing_or_invalid_key_is_rejected(auth_api):
    assert auth_api.post("/api/workouts/", PAYLOAD, format="json").status_code == 400
    assert post(auth_api, "not-a-uuid").status_code == 400
    assert Workout.objects.count() == 0


def test_retry_with_same_key_replays_original_response(auth_api):
    key = uuid.uuid4()

    first = post(auth_api, key)
    retry = post(auth_api, key)

    assert first.status_code == retry.status_code == 201
    assert retry.json() == first.json()
    assert retry.headers["Idempotent-Replayed"] == "true"
    assert Workout.objects.count() == 1


def test_same_key_with_different_body_is_rejected(auth_api):
    key = uuid.uuid4()
    post(auth_api, key)

    response = post(auth_api, key, {**PAYLOAD, "duration_minutes": 99})

    assert response.status_code == 422
    assert Workout.objects.count() == 1


def test_request_in_flight_returns_409(auth_api, user):
    key = uuid.uuid4()
    cache.add(f"idem:{user.pk}:{key}:lock", 1, timeout=30)  # Another request holds the lock.

    response = post(auth_api, key)

    assert response.status_code == 409
    assert response.headers["Retry-After"] == "1"
    assert Workout.objects.count() == 0


def test_validation_error_does_not_consume_the_key(auth_api):
    key = uuid.uuid4()

    assert post(auth_api, key, {**PAYLOAD, "duration_minutes": 0}).status_code == 400
    assert post(auth_api, key).status_code == 201


def test_keys_are_scoped_per_user(auth_api, other_user):
    key = uuid.uuid4()
    other = APIClient()
    other.force_authenticate(other_user)

    assert post(auth_api, key).status_code == 201
    assert post(other, key).status_code == 201
    assert Workout.objects.count() == 2


def test_database_is_the_safety_net_when_redis_forgets(auth_api):
    key = uuid.uuid4()
    first = post(auth_api, key)
    cache.clear()  # Redis restarted / key evicted.

    retry = post(auth_api, key)

    assert retry.status_code == 201
    assert retry.json()["id"] == first.json()["id"]
    assert Workout.objects.count() == 1


def test_database_constraint_holds_when_redis_is_down(auth_api):
    key = uuid.uuid4()
    with patch("apps.core.safe_cache.cache") as broken:
        for method in ("get", "set", "add", "delete", "delete_many"):
            getattr(broken, method).side_effect = ConnectionError("redis down")
        first = post(auth_api, key)
        retry = post(auth_api, key)

    assert first.status_code == retry.status_code == 201
    assert Workout.objects.count() == 1


@pytest.mark.django_db(transaction=True)
def test_concurrent_duplicates_create_exactly_one_workout(user):
    """The lab's "double tap" scenario: N identical requests at the same instant."""
    key = uuid.uuid4()

    def send(_):
        try:
            client = APIClient()
            client.force_authenticate(user)
            return post(client, key).status_code
        finally:
            connection.close()  # Each thread owns a DB connection.

    with ThreadPoolExecutor(max_workers=10) as pool:
        statuses = list(pool.map(send, range(10)))

    assert Workout.objects.count() == 1
    assert statuses.count(201) >= 1
    assert set(statuses) <= {201, 409}
