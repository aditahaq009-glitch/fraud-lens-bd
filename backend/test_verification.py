import os
from uuid import uuid4
from types import SimpleNamespace
from unittest.mock import MagicMock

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
from auth import get_current_user
from models import ScamReport, VerificationVote
from evidence_models import Evidence
import uploads


PNG_CONTENT = b"\x89PNG\r\n\x1a\n" + b"test-data"


@pytest.fixture
def setup_test(monkeypatch, tmp_path):
    owner = SimpleNamespace(id=uuid4(), role="user")
    reviewer = SimpleNamespace(id=uuid4(), role="user")
    moderator = SimpleNamespace(id=uuid4(), role="moderator")

    evidence_id = uuid4()
    filename = f"{evidence_id}.png"

    evidence = SimpleNamespace(
        id=evidence_id,
        user_id=owner.id,
        filename=filename,
        content_type="image/png",
        file_size=len(PNG_CONTENT),
    )

    report = SimpleNamespace(
        id=uuid4(),
        user_id=owner.id,
        share_evidence=True,
        evidence_files=[filename],
    )

    (tmp_path / filename).write_bytes(PNG_CONTENT)
    monkeypatch.setattr(uploads, "UPLOAD_DIR", tmp_path)

    db = MagicMock()

    report_query = MagicMock()
    evidence_query = MagicMock()

    report_query.filter.return_value.first.return_value = report
    evidence_query.filter.return_value.first.return_value = evidence
    evidence_query.filter.return_value.all.return_value = [evidence]

    def query(model):
        if model is ScamReport:
            return report_query
        if model is Evidence:
            return evidence_query
        raise AssertionError("Unexpected database query")

    db.query.side_effect = query

    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: reviewer

    client = TestClient(app)

    yield SimpleNamespace(
        client=client,
        db=db,
        owner=owner,
        reviewer=reviewer,
        moderator=moderator,
        report=report,
        evidence=evidence,
        report_query=report_query,
        evidence_query=evidence_query,
        upload_dir=tmp_path,
        list_url=f"/reports/{report.id}/evidence",
        file_url=f"/reports/{report.id}/evidence/{evidence.id}",
    )

    app.dependency_overrides.clear()
    client.close()


def test_shared_evidence_listing(setup_test):
    response = setup_test.client.get(setup_test.list_url)

    assert response.status_code == 200
    assert response.json()["total"] == 1

    item = response.json()["evidence"][0]

    assert item["id"] == str(setup_test.evidence.id)
    assert "filename" not in item
    assert "user_id" not in item
    assert "original_name" not in item


def test_shared_evidence_download(setup_test):
    response = setup_test.client.get(setup_test.file_url)

    assert response.status_code == 200
    assert response.content == PNG_CONTENT
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("endpoint", ["list_url", "file_url"])
def test_private_evidence_blocked(setup_test, endpoint):
    setup_test.report.share_evidence = False

    response = setup_test.client.get(
        getattr(setup_test, endpoint)
    )

    assert response.status_code == 403


@pytest.mark.parametrize("endpoint", ["list_url", "file_url"])
def test_guest_access_blocked(setup_test, endpoint):
    app.dependency_overrides.pop(get_current_user)

    response = setup_test.client.get(
        getattr(setup_test, endpoint)
    )

    assert response.status_code == 401


@pytest.mark.parametrize("endpoint", ["list_url", "file_url"])
def test_missing_report(setup_test, endpoint):
    setup_test.report_query.filter.return_value.first.return_value = None

    response = setup_test.client.get(
        getattr(setup_test, endpoint)
    )

    assert response.status_code == 404


def test_evidence_not_linked_to_report(setup_test):
    setup_test.evidence_query.filter.return_value.first.return_value = None

    response = setup_test.client.get(setup_test.file_url)

    assert response.status_code == 404


def test_missing_shared_evidence_file(setup_test):
    (
        setup_test.upload_dir / setup_test.evidence.filename
    ).unlink()

    response = setup_test.client.get(setup_test.file_url)

    assert response.status_code == 404


@pytest.mark.parametrize("endpoint", ["list_url", "file_url"])
def test_owner_can_access_private_evidence(setup_test, endpoint):
    setup_test.report.share_evidence = False

    app.dependency_overrides[get_current_user] = (
        lambda: setup_test.owner
    )

    response = setup_test.client.get(
        getattr(setup_test, endpoint)
    )

    assert response.status_code == 200


@pytest.mark.parametrize("endpoint", ["list_url", "file_url"])
def test_moderator_can_access_private_evidence(setup_test, endpoint):
    setup_test.report.share_evidence = False

    app.dependency_overrides[get_current_user] = (
        lambda: setup_test.moderator
    )

    response = setup_test.client.get(
        getattr(setup_test, endpoint)
    )

    assert response.status_code == 200


def test_empty_evidence_list(setup_test):
    setup_test.report.evidence_files = []
    setup_test.evidence_query.filter.return_value.all.return_value = []

    response = setup_test.client.get(setup_test.list_url)

    assert response.status_code == 200
    assert response.json()["total"] == 0
    assert response.json()["evidence"] == []

@pytest.fixture
def voting_setup(setup_test):
    s = setup_test

    s.evidence.user_id = s.reviewer.id

    vote_query = MagicMock()
    vote_query.filter.return_value.first.return_value = None

    def query(model):
        if model is ScamReport:
            return s.report_query
        if model is Evidence:
            return s.evidence_query
        if model is VerificationVote:
            return vote_query
        raise AssertionError("Unexpected database query")

    s.db.query.side_effect = query

    def refresh_vote(vote):
        from datetime import datetime, timezone

        vote.id = uuid4()
        vote.created_at = datetime.now(timezone.utc)

    s.db.refresh.side_effect = refresh_vote

    s.vote_query = vote_query
    s.vote_url = f"/reports/{s.report.id}/vote"

    s.payload = {
        "vote_type": "credible",
        "evidence_files": [s.evidence.filename],
    }

    return s


def test_successful_evidence_backed_vote(voting_setup):
    s = voting_setup

    response = s.client.post(s.vote_url, json=s.payload)

    assert response.status_code == 201

    saved_vote = s.db.add.call_args.args[0]

    assert saved_vote.user_id == s.reviewer.id
    assert saved_vote.report_id == s.report.id
    assert saved_vote.vote_type == "credible"
    assert saved_vote.evidence_files == [s.evidence.filename]
    assert "evidence_files" not in response.json()

    s.db.commit.assert_called_once()


def test_vote_without_evidence(voting_setup):
    s = voting_setup

    response = s.client.post(
        s.vote_url,
        json={"vote_type": "credible"},
    )

    assert response.status_code == 422
    s.db.add.assert_not_called()


def test_vote_with_empty_evidence(voting_setup):
    s = voting_setup
    s.payload["evidence_files"] = []

    response = s.client.post(s.vote_url, json=s.payload)

    assert response.status_code == 422
    s.db.add.assert_not_called()


def test_vote_with_too_many_files(voting_setup):
    s = voting_setup
    s.payload["evidence_files"] = [
        f"{uuid4()}.png" for _ in range(6)
    ]

    response = s.client.post(s.vote_url, json=s.payload)

    assert response.status_code == 422
    s.db.add.assert_not_called()


def test_unauthorized_vote_evidence(voting_setup):
    s = voting_setup

    s.evidence_query.filter.return_value.first.return_value = None

    response = s.client.post(s.vote_url, json=s.payload)

    assert response.status_code == 403
    s.db.add.assert_not_called()


def test_duplicate_vote_evidence(voting_setup):
    s = voting_setup

    s.payload["evidence_files"] = [
        s.evidence.filename,
        s.evidence.filename,
    ]

    response = s.client.post(s.vote_url, json=s.payload)

    assert response.status_code == 400
    s.db.add.assert_not_called()


def test_missing_vote_evidence_file(voting_setup):
    s = voting_setup

    (s.upload_dir / s.evidence.filename).unlink()

    response = s.client.post(s.vote_url, json=s.payload)

    assert response.status_code == 404
    s.db.add.assert_not_called()


def test_self_voting_blocked(voting_setup):
    s = voting_setup

    app.dependency_overrides[get_current_user] = (
        lambda: s.owner
    )

    response = s.client.post(s.vote_url, json=s.payload)

    assert response.status_code == 403
    s.db.add.assert_not_called()


def test_duplicate_voting_blocked(voting_setup):
    s = voting_setup

    s.vote_query.filter.return_value.first.return_value = (
        SimpleNamespace(id=uuid4())
    )

    response = s.client.post(s.vote_url, json=s.payload)

    assert response.status_code == 409
    s.db.add.assert_not_called()


def test_unauthenticated_voting_blocked(voting_setup):
    s = voting_setup

    app.dependency_overrides.pop(get_current_user)

    response = s.client.post(s.vote_url, json=s.payload)

    assert response.status_code == 401
    s.db.add.assert_not_called()


def test_vote_on_missing_report(voting_setup):
    s = voting_setup

    s.report_query.filter.return_value.first.return_value = None

    response = s.client.post(s.vote_url, json=s.payload)

    assert response.status_code == 404
    s.db.add.assert_not_called()


def test_invalid_vote_type(voting_setup):
    s = voting_setup

    s.payload["vote_type"] = "invalid"

    response = s.client.post(s.vote_url, json=s.payload)

    assert response.status_code == 422
    s.db.add.assert_not_called()
