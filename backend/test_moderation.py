import os
from uuid import uuid4
from datetime import datetime, timezone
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
from moderation_models import ModerationDecision
from moderation import calculate_reporter_trust


@pytest.fixture
def setup_test():
    reporter = SimpleNamespace(
        id=uuid4(), role="user"
    )

    moderator = SimpleNamespace(
        id=uuid4(), role="moderator"
    )

    report = SimpleNamespace(
        id=uuid4(),
        user_id=reporter.id,
        status="Unverified",
        evidence_files=["test_evidence.png"]
    )

    db = MagicMock()

    report_query = MagicMock()

    report_query.filter.return_value.with_for_update.return_value.first.return_value = report

    report_query.filter.return_value.first.return_value = report

    vote_query = MagicMock()
    vote_query.filter.return_value.count.side_effect = [2, 0]

    def query(model):
        if model is ScamReport:
            return report_query

        if model is VerificationVote:
            return vote_query

        raise AssertionError("Unexpected database query")

    db.query.side_effect = query

    def refresh_decision(decision):
        decision.id = uuid4()
        decision.created_at = datetime.now(timezone.utc)

    db.refresh.side_effect = refresh_decision

    app.dependency_overrides[get_db] = lambda: db

    app.dependency_overrides[get_current_user] = (
        lambda: moderator
    )

    client = TestClient(app)

    yield SimpleNamespace(
        client=client,
        db=db,
        reporter=reporter,
        moderator=moderator,
        report=report,
        report_query=report_query,
        url=f"/moderation/reports/{report.id}/decision",
        payload={
            "new_status": "Verified",
            "reason": "Supporting evidence reviewed by moderator."
        }
    )

    app.dependency_overrides.clear()
    client.close()


def test_moderator_can_verify_report(setup_test):
    s = setup_test

    response = s.client.post(s.url, json=s.payload)

    assert response.status_code == 201
    assert s.report.status == "Verified"
    assert response.json()["new_status"] == "Verified"

    s.db.commit.assert_called_once()


def test_moderator_can_dismiss_report(setup_test):
    s = setup_test

    s.payload["new_status"] = "Dismissed"

    response = s.client.post(s.url, json=s.payload)

    assert response.status_code == 201
    assert s.report.status == "Dismissed"


def test_moderation_audit_record(setup_test):
    s = setup_test

    response = s.client.post(s.url, json=s.payload)

    assert response.status_code == 201

    audit = s.db.add.call_args.args[0]

    assert audit.report_id == s.report.id
    assert audit.moderator_id == s.moderator.id
    assert audit.previous_status == "Unverified"
    assert audit.new_status == "Verified"
    assert audit.reason == s.payload["reason"]


def test_regular_user_cannot_moderate(setup_test):
    s = setup_test

    app.dependency_overrides[get_current_user] = (
        lambda: s.reporter
    )

    response = s.client.post(s.url, json=s.payload)

    assert response.status_code == 403
    s.db.add.assert_not_called()


def test_guest_cannot_moderate(setup_test):
    s = setup_test

    app.dependency_overrides.pop(get_current_user)

    response = s.client.post(s.url, json=s.payload)

    assert response.status_code == 401


def test_self_moderation_blocked(setup_test):
    s = setup_test

    s.report.user_id = s.moderator.id

    response = s.client.post(s.url, json=s.payload)

    assert response.status_code == 403
    s.db.add.assert_not_called()


def test_missing_report(setup_test):
    s = setup_test

    s.report_query.filter.return_value.with_for_update.return_value.first.return_value = None

    response = s.client.post(s.url, json=s.payload)

    assert response.status_code == 404


@pytest.mark.parametrize(
    "status",
    ["Verified", "Dismissed", "Disputed"]
)
def test_invalid_status_transition(setup_test, status):
    s = setup_test

    s.report.status = status

    response = s.client.post(s.url, json=s.payload)

    assert response.status_code == 409
    s.db.add.assert_not_called()


def test_invalid_decision_status(setup_test):
    s = setup_test

    s.payload["new_status"] = "Invalid"

    response = s.client.post(s.url, json=s.payload)

    assert response.status_code == 422


def test_short_decision_reason(setup_test):
    s = setup_test

    s.payload["reason"] = "Short"

    response = s.client.post(s.url, json=s.payload)

    assert response.status_code == 422


def test_blank_decision_reason(setup_test):
    s = setup_test

    s.payload["reason"] = " " * 20

    response = s.client.post(s.url, json=s.payload)

    assert response.status_code == 422


def test_moderation_commit_failure(setup_test):
    s = setup_test

    s.db.commit.side_effect = RuntimeError(
        "Database failure"
    )

    with pytest.raises(RuntimeError):
        s.client.post(s.url, json=s.payload)

    s.db.rollback.assert_called_once()


@pytest.mark.parametrize(
    "statuses, expected_score",
    [
        ([], 50.0),
        (["Verified"], 60.0),
        (["Dismissed"], 40.0),
        (["Verified"] * 3, 71.43),
        (["Dismissed"] * 3, 28.57),
        (["Verified", "Dismissed"], 50.0),
        (["Unverified", "Disputed"], 50.0),
        (["Verified", "Unverified", "Disputed"], 60.0),
    ]
)
def test_reporter_trust_score(statuses, expected_score):
    db = MagicMock()

    db.query.return_value.filter.return_value.all.return_value = [
        SimpleNamespace(status=status)
        for status in statuses
    ]

    result = calculate_reporter_trust(uuid4(), db)

    assert result.trust_score == expected_score
    assert 0 <= result.trust_score <= 100
    assert result.total_reports == len(statuses)
    assert result.verified_reports == statuses.count("Verified")
    assert result.dismissed_reports == statuses.count("Dismissed")
    assert result.pending_reports == (
        statuses.count("Unverified")
        + statuses.count("Disputed")
    )
@pytest.mark.parametrize(
    "path",
    [
        "/moderation/reports",
        "/moderation/reports/{id}/evidence",
        "/moderation/reports/{id}/history",
    ]
)
def test_moderator_endpoints_block_regular_users(
    setup_test, path
):
    s = setup_test

    app.dependency_overrides[get_current_user] = (
        lambda: s.reporter
    )

    response = s.client.get(
        path.replace("{id}", str(s.report.id))
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "path",
    [
        "/moderation/reports",
        "/moderation/reports/{id}/evidence",
        "/moderation/reports/{id}/history",
    ]
)
def test_moderator_endpoints_block_guests(
    setup_test, path
):
    s = setup_test

    app.dependency_overrides.pop(get_current_user)

    response = s.client.get(
        path.replace("{id}", str(s.report.id))
    )

    assert response.status_code == 401


def test_empty_moderation_queue(setup_test):
    s = setup_test

    s.report_query.filter.return_value.order_by.return_value.all.return_value = []

    response = s.client.get("/moderation/reports")

    assert response.status_code == 200
    assert response.json()["total"] == 0
    assert response.json()["reports"] == []


def test_personal_trust_endpoint(setup_test):
    s = setup_test

    app.dependency_overrides[get_current_user] = (
        lambda: s.reporter
    )

    s.report_query.filter.return_value.all.return_value = [
        SimpleNamespace(status="Verified"),
        SimpleNamespace(status="Unverified"),
    ]

    response = s.client.get("/moderation/trust/me")

    assert response.status_code == 200
    assert response.json()["trust_score"] == 60.0
    assert response.json()["total_reports"] == 2
    assert response.json()["pending_reports"] == 1


def test_guest_cannot_access_trust_score(setup_test):
    s = setup_test

    app.dependency_overrides.pop(get_current_user)

    response = s.client.get("/moderation/trust/me")

    assert response.status_code == 401


@pytest.mark.parametrize("endpoint", ["evidence", "history"])
def test_review_missing_report(setup_test, endpoint):
    s = setup_test

    s.report_query.filter.return_value.first.return_value = None

    response = s.client.get(
        f"/moderation/reports/{s.report.id}/{endpoint}"
    )

    assert response.status_code == 404


def test_empty_moderation_history(setup_test):
    s = setup_test

    history_query = MagicMock()

    history_query.filter.return_value.order_by.return_value.all.return_value = []

    def query(model):
        if model is ScamReport:
            return s.report_query
        if model is ModerationDecision:
            return history_query
        raise AssertionError("Unexpected database query")

    s.db.query.side_effect = query

    response = s.client.get(
        f"/moderation/reports/{s.report.id}/history"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_report_evidence_inspection(setup_test):
    s = setup_test

    filename = f"{uuid4()}.png"
    s.report.evidence_files = [filename]

    item = SimpleNamespace(
        id=uuid4(),
        original_name="test.png",
        content_type="image/png",
        file_size=1024
    )

    evidence_query = MagicMock()
    evidence_query.filter.return_value.all.return_value = [item]

    vote_query = MagicMock()
    vote_query.filter.return_value.all.return_value = []

    def query(model):
        if model is ScamReport:
            return s.report_query
        if model is Evidence:
            return evidence_query
        if model is VerificationVote:
            return vote_query
        raise AssertionError("Unexpected database query")

    s.db.query.side_effect = query

    response = s.client.get(
        f"/moderation/reports/{s.report.id}/evidence"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["report_evidence"]) == 1
    assert data["report_evidence"][0]["id"] == str(item.id)
    assert data["community_votes"] == []
