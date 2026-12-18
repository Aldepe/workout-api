import pytest

from apps.users.models import User

PASSWORD = "s3cure-pass-123"


@pytest.mark.django_db
def test_register_normalizes_email_and_hides_password(api):
    response = api.post(
        "/api/auth/register/", {"email": "Nuevo@Example.com", "password": PASSWORD}, format="json"
    )

    assert response.status_code == 201
    assert response.json()["email"] == "nuevo@example.com"
    assert "password" not in response.json()
    assert User.objects.get(email="nuevo@example.com").check_password(PASSWORD)


def test_register_rejects_duplicate_email_case_insensitively(api, user):
    response = api.post(
        "/api/auth/register/", {"email": "ANA@example.com", "password": PASSWORD}, format="json"
    )

    assert response.status_code == 400
    assert "email" in response.json()


@pytest.mark.django_db
def test_register_rejects_weak_password(api):
    response = api.post(
        "/api/auth/register/", {"email": "x@example.com", "password": "123"}, format="json"
    )

    assert response.status_code == 400


def test_login_with_email_returns_jwt_pair_that_grants_access(api, user):
    tokens = api.post(
        "/api/auth/token/", {"email": user.email, "password": PASSWORD}, format="json"
    ).json()

    assert {"access", "refresh"} <= tokens.keys()
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    assert api.get("/api/me/").json()["email"] == user.email


def test_logout_blacklists_refresh_token(api, user):
    tokens = api.post(
        "/api/auth/token/", {"email": user.email, "password": PASSWORD}, format="json"
    ).json()

    assert api.post("/api/auth/logout/", {"refresh": tokens["refresh"]}).status_code == 200
    reuse = api.post("/api/auth/token/refresh/", {"refresh": tokens["refresh"]})
    assert reuse.status_code == 401


@pytest.mark.django_db
def test_protected_endpoints_require_authentication(api):
    assert api.get("/api/me/").status_code == 401
    assert api.get("/api/workouts/").status_code == 401
