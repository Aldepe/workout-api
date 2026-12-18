import copy
import uuid

import pytest
from django.conf import settings as django_settings
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.users.models import User
from config.celery import app as celery_app


@pytest.fixture(autouse=True)
def isolated_cache(settings):
    """Each test gets an empty Redis DB of its own (DB 2), never the dev cache."""
    settings.CACHES = {
        "default": {
            **django_settings.CACHES["default"],
            "LOCATION": f"{django_settings.REDIS_URL}/2",
            "KEY_PREFIX": "test",
        }
    }
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def eager_celery():
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True
    yield
    celery_app.conf.task_always_eager = False


@pytest.fixture
def throttle_rates(settings):
    """Override rate limits for one test: throttle_rates(user_write="3/min")."""

    def apply(**rates):
        rest = copy.deepcopy(settings.REST_FRAMEWORK)
        rest["DEFAULT_THROTTLE_RATES"].update(rates)
        settings.REST_FRAMEWORK = rest

    return apply


@pytest.fixture
def user(db) -> User:
    return User.objects.create_user(email="ana@example.com", password="s3cure-pass-123")


@pytest.fixture
def other_user(db) -> User:
    return User.objects.create_user(email="luis@example.com", password="s3cure-pass-123")


@pytest.fixture
def api() -> APIClient:
    return APIClient()


@pytest.fixture
def auth_api(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def idem_key() -> dict:
    """Headers with a fresh Idempotency-Key, as a client would send per intent."""
    return {"HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())}
