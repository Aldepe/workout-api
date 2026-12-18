import pytest
from rest_framework.test import APIClient

from apps.users.models import User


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
