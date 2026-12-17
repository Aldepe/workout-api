from unittest.mock import patch

import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_ok_when_dependencies_are_up():
    response = APIClient().get("/health/")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "checks": {"database": "ok", "redis": "ok"},
    }


@pytest.mark.django_db
def test_health_returns_503_when_redis_is_down():
    with patch("apps.core.views.cache.set", side_effect=ConnectionError("redis down")):
        response = APIClient().get("/health/")

    assert response.status_code == 503
    assert response.json()["checks"]["redis"] == "error"
