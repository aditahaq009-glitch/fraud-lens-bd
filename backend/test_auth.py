
import os
from uuid import uuid4
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

for key, value in {
    "DB_USER": "test",
    "DB_PASSWORD": "test",
    "DB_HOST": "localhost",
    "DB_PORT": "5432",
    "DB_NAME": "test",
}.items():
    os.environ.setdefault(key, value)

from fastapi.testclient import TestClient
from main import app
from database import get_db
from auth_models import User


@pytest.fixture
def auth_setup():
    db = MagicMock()
    query = MagicMock()

    db.query.return_value = query

    def refresh_user(user):
        user.id = user.id or uuid4()
        user.created_at = datetime.now(timezone.utc)

    db.refresh.side_effect = refresh_user

    app.dependency_overrides[get_db] = lambda: db

    client = TestClient(app)

    yield SimpleNamespace(
        client=client,
        db=db,
        query=query
    )

    app.dependency_overrides.clear()
    client.close()


def test_google_new_user_registration(
    auth_setup, monkeypatch
):
    s = auth_setup
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id")

    s.query.filter.return_value.first.side_effect = [
        None, None
    ]

    google_info = {
        "sub": "google-user-123",
        "email": "new@example.com",
        "email_verified": True,
        "name": "New User"
    }

    with patch(
        "auth.id_token.verify_oauth2_token",
        return_value=google_info
    ), patch(
        "auth.create_access_token",
        return_value="test-jwt"
    ):
        response = s.client.post(
            "/auth/google",
            json={"credential": "valid-token"}
        )

    assert response.status_code == 200
    assert response.json()["access_token"] == "test-jwt"
    assert response.json()["user"]["role"] == "user"

    s.db.add.assert_called_once()
    s.db.commit.assert_called_once()


def test_existing_google_user_login(
    auth_setup, monkeypatch
):
    s = auth_setup
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id")

    user = SimpleNamespace(
        id=uuid4(),
        full_name="Existing User",
        email="existing@example.com",
        role="user",
        created_at=datetime.now(timezone.utc)
    )

    s.query.filter.return_value.first.return_value = user

    google_info = {
        "sub": "google-user-123",
        "email": "existing@example.com",
        "email_verified": True,
        "name": "Existing User"
    }

    with patch(
        "auth.id_token.verify_oauth2_token",
        return_value=google_info
    ), patch(
        "auth.create_access_token",
        return_value="test-jwt"
    ):
        response = s.client.post(
            "/auth/google",
            json={"credential": "valid-token"}
        )

    assert response.status_code == 200
    assert response.json()["user"]["email"] == user.email

    s.db.add.assert_not_called()
    s.db.commit.assert_not_called()


def test_invalid_google_token(
    auth_setup, monkeypatch
):
    s = auth_setup
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id")

    with patch(
        "auth.id_token.verify_oauth2_token",
        side_effect=ValueError("Invalid token")
    ):
        response = s.client.post(
            "/auth/google",
            json={"credential": "invalid-token"}
        )

    assert response.status_code == 401


def test_unverified_google_email(
    auth_setup, monkeypatch
):
    s = auth_setup
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id")

    with patch(
        "auth.id_token.verify_oauth2_token",
        return_value={
            "sub": "google-123",
            "email": "test@example.com",
            "email_verified": False
        }
    ):
        response = s.client.post(
            "/auth/google",
            json={"credential": "valid-token"}
        )

    assert response.status_code == 403
    s.db.add.assert_not_called()


def test_existing_email_account_conflict(
    auth_setup, monkeypatch
):
    s = auth_setup
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id")

    existing_user = SimpleNamespace(
        id=uuid4(),
        email="existing@example.com"
    )

    s.query.filter.return_value.first.side_effect = [
        None, existing_user
    ]

    with patch(
        "auth.id_token.verify_oauth2_token",
        return_value={
            "sub": "google-123",
            "email": "existing@example.com",
            "email_verified": True
        }
    ):
        response = s.client.post(
            "/auth/google",
            json={"credential": "valid-token"}
        )

    assert response.status_code == 409
    s.db.add.assert_not_called()


def test_google_login_without_configuration(
    auth_setup, monkeypatch
):
    s = auth_setup
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)

    response = s.client.post(
        "/auth/google",
        json={"credential": "valid-token"}
    )

    assert response.status_code == 503
    s.db.add.assert_not_called()
