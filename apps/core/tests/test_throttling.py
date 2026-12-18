from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pytest
from django.db import connection
from rest_framework.test import APIClient

PASSWORD = "s3cure-pass-123"


def test_read_limit_returns_429_with_retry_after(auth_api, throttle_rates):
    throttle_rates(user_read="3/min")

    statuses = [auth_api.get("/api/stats/records/").status_code for _ in range(5)]

    assert statuses == [200, 200, 200, 429, 429]
    blocked = auth_api.get("/api/stats/records/")
    assert 0 < int(blocked.headers["Retry-After"]) <= 60


def test_read_and_write_limits_are_independent(auth_api, throttle_rates):
    throttle_rates(user_read="2/min", user_write="1/min")
    for _ in range(2):
        auth_api.get("/api/workouts/")

    assert auth_api.get("/api/workouts/").status_code == 429
    # Writes have their own budget (the 400 is the missing Idempotency-Key, not a 429).
    assert auth_api.post("/api/workouts/", {}, format="json").status_code == 400
    assert auth_api.post("/api/workouts/", {}, format="json").status_code == 429


def test_limits_are_per_user(auth_api, other_user, throttle_rates):
    throttle_rates(user_read="1/min")
    other = APIClient()
    other.force_authenticate(other_user)

    assert auth_api.get("/api/me/").status_code == 200
    assert auth_api.get("/api/me/").status_code == 429
    assert other.get("/api/me/").status_code == 200


def test_login_is_limited_per_ip_and_spoofed_forwarded_for_is_ignored(api, user, throttle_rates):
    throttle_rates(auth="3/min")
    wrong = {"email": user.email, "password": "wrong-password"}

    statuses = [
        api.post("/api/auth/token/", wrong, HTTP_X_FORWARDED_FOR=f"10.0.0.{i}").status_code
        for i in range(5)
    ]

    assert statuses == [401, 401, 401, 429, 429]


def test_forwarded_for_is_used_only_with_trusted_proxies(api, user, throttle_rates, settings):
    throttle_rates(auth="1/min")
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "NUM_PROXIES": 1}
    wrong = {"email": user.email, "password": "wrong-password"}

    # Behind our proxy, each real client (rightmost XFF hop) has its own budget.
    first = api.post("/api/auth/token/", wrong, HTTP_X_FORWARDED_FOR="203.0.113.1")
    second = api.post("/api/auth/token/", wrong, HTTP_X_FORWARDED_FOR="203.0.113.2")

    assert first.status_code == second.status_code == 401


def test_health_is_never_throttled(api, throttle_rates, db):
    throttle_rates(anon="1/min")

    assert all(api.get("/health/").status_code == 200 for _ in range(3))


def test_throttle_fails_open_when_redis_is_down(auth_api, throttle_rates):
    throttle_rates(user_read="1/min")
    with patch("apps.core.throttling.AtomicFixedWindowThrottle.cache") as broken:
        broken.add.side_effect = ConnectionError("redis down")
        statuses = [auth_api.get("/api/me/").status_code for _ in range(3)]

    assert statuses == [200, 200, 200]


@pytest.mark.django_db(transaction=True)
def test_limit_is_exact_under_concurrent_burst(user, throttle_rates):
    """DRF's GET+SET throttle overshoots here; the atomic INCR one must not."""
    throttle_rates(user_read="5/min")

    def send(_):
        try:
            client = APIClient()
            client.force_authenticate(user)
            return client.get("/api/me/").status_code
        finally:
            connection.close()  # Each thread owns a DB connection.

    with ThreadPoolExecutor(max_workers=20) as pool:
        statuses = list(pool.map(send, range(40)))

    assert statuses.count(200) == 5
    assert statuses.count(429) == 35
