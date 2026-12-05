import os
from uuid import uuid4
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

# Dummy configuration for automated testing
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
from auth import get_current_user
import uploads


PNG_CONTENT = b"\x89PNG\r\n\x1a\n" + b"test-data"


@pytest.fixture
def setup_test(monkeypatch, tmp_path):
    owner = SimpleNamespace(id=uuid4(), role="user")
    other_user = SimpleNamespace(id=uuid4(), role="user")
    moderator = SimpleNamespace(id=uuid4(), role="moderator")

    evidence_id = uuid4()
    filename = f"{evidence_id}.png"

    evidence = SimpleNamespace(
        id=evidence_id,
        user_id=owner.id,
        filename=filename,
        original_name="test.png",
        content_type="image/png",
        file_size=len(PNG_CONTENT),
    )

    (tmp_path / filename).write_bytes(PNG_CONTENT)

    monkeypatch.setattr(uploads, "UPLOAD_DIR", tmp_path)

    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = evidence

    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: owner

    client = TestClient(app)

    yield SimpleNamespace(
        client=client,
        db=db,
        owner=owner,
        other_user=other_user,
        moderator=moderator,
        evidence=evidence,
        upload_dir=tmp_path,
    )

    app.dependency_overrides.clear()
    client.close()


def test_valid_evidence_upload(setup_test):
    response = setup_test.client.post(
        "/evidence/upload",
        files={"file": ("test.png", PNG_CONTENT, "image/png")},
    )

    assert response.status_code == 200

    data = response.json()

    saved = setup_test.db.add.call_args.args[0]

    assert saved.user_id == setup_test.owner.id
    assert saved.filename == data["filename"]
    assert saved.file_size == len(PNG_CONTENT)
    assert (setup_test.upload_dir / saved.filename).exists()

    setup_test.db.commit.assert_called_once()


def test_invalid_file_type(setup_test):
    response = setup_test.client.post(
        "/evidence/upload",
        files={"file": ("test.txt", b"test", "text/plain")},
    )

    assert response.status_code == 400
    setup_test.db.add.assert_not_called()


def test_invalid_file_signature(setup_test):
    response = setup_test.client.post(
        "/evidence/upload",
        files={"file": ("fake.png", b"invalid", "image/png")},
    )

    assert response.status_code == 400
    setup_test.db.add.assert_not_called()


@pytest.mark.parametrize(
    "size, expected_status",
    [
        (5 * 1024 * 1024 - 1, 200),
        (5 * 1024 * 1024, 200),
        (5 * 1024 * 1024 + 1, 413),
    ],
)
def test_evidence_size_boundary(setup_test, size, expected_status):
    signature = b"\x89PNG\r\n\x1a\n"
    content = signature + b"x" * (size - len(signature))

    response = setup_test.client.post(
        "/evidence/upload",
        files={"file": ("test.png", content, "image/png")},
    )

    assert response.status_code == expected_status


def test_unauthenticated_evidence_access(setup_test):
    app.dependency_overrides.pop(get_current_user)

    response = setup_test.client.get(
        f"/evidence/{setup_test.evidence.id}"
    )

    assert response.status_code == 401


def test_owner_can_access_evidence(setup_test):
    response = setup_test.client.get(
        f"/evidence/{setup_test.evidence.id}"
    )

    assert response.status_code == 200
    assert response.content == PNG_CONTENT
    assert response.headers["cache-control"] == "private, no-store"


def test_other_user_cannot_access_evidence(setup_test):
    app.dependency_overrides[get_current_user] = (
        lambda: setup_test.other_user
    )

    response = setup_test.client.get(
        f"/evidence/{setup_test.evidence.id}"
    )

    assert response.status_code == 403


def test_moderator_can_access_evidence(setup_test):
    app.dependency_overrides[get_current_user] = (
        lambda: setup_test.moderator
    )

    response = setup_test.client.get(
        f"/evidence/{setup_test.evidence.id}"
    )

    assert response.status_code == 200


def test_missing_evidence(setup_test):
    setup_test.db.query.return_value.filter.return_value.first.return_value = None

    response = setup_test.client.get(
        f"/evidence/{uuid4()}"
    )

    assert response.status_code == 404


def test_missing_evidence_file(setup_test):
    (setup_test.upload_dir / setup_test.evidence.filename).unlink()

    response = setup_test.client.get(
        f"/evidence/{setup_test.evidence.id}"
    )

    assert response.status_code == 404


def test_unauthorized_evidence_attachment(setup_test):
    app.dependency_overrides[get_current_user] = (
        lambda: setup_test.other_user
    )

    setup_test.db.query.return_value.filter.return_value.first.return_value = None

    response = setup_test.client.post(
        "/reports",
        json={
            "scam_type": "Phishing",
            "platform": "Website",
            "description": "Testing unauthorized evidence attachment.",
            "evidence_files": [setup_test.evidence.filename],
        },
    )

    assert response.status_code == 403
    setup_test.db.add.assert_not_called()
