import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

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

import user_profile
from auth import get_current_user
from database import get_db
from dispute_models import Dispute
from main import app
from models import ScamReport, VerificationVote
from moderation_models import ModerationDecision
from schemas import ReporterTrustResponse
from user_profile_utils import MAX_NOTIFICATIONS, build_notifications

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)


def make_report(status="Unverified", days_ago=1, identifier="01711111111"):
    return SimpleNamespace(
        id=uuid4(),
        user_id=uuid4(),
        scam_type="Fake online shopping / E-commerce",
        platform="Facebook",
        incident_date=None,
        suspicious_identifier=identifier,
        description="Seller never delivered the product after payment.",
        amount_bdt=500.0,
        status=status,
        share_evidence=False,
        created_at=NOW - timedelta(days=days_ago),
    )


def make_decision(report, new_status="Verified", days_ago=0):
    return SimpleNamespace(
        id=uuid4(),
        report_id=report.id,
        new_status=new_status,
        reason="Evidence reviewed by moderator.",
        created_at=NOW - timedelta(days=days_ago),
    )


def make_dispute(report, status="Pending", dispute_type="Appeal"):
    return SimpleNamespace(
        id=uuid4(),
        report_id=report.id,
        user_id=uuid4(),
        dispute_type=dispute_type,
        reason="I have new counter evidence to share.",
        previous_report_status="Dismissed",
        status=status,
        moderator_id=None,
        resolution_reason=(
            "Counter evidence accepted." if status != "Pending" else None
        ),
        created_at=NOW - timedelta(days=3),
        resolved_at=(NOW - timedelta(days=1) if status != "Pending" else None),
    )


# ---------------- build_notifications (pure) ----------------

def test_unverified_report_creates_awaiting_review_notification():
    report = make_report("Unverified")

    result = build_notifications([report], [], [], now=NOW)

    assert len(result) == 1
    assert result[0]["title"] == "Report awaiting review"
    assert result[0]["kind"] == "report"
    assert result[0]["report_id"] == str(report.id)


def test_verified_decision_creates_moderation_notification():
    report = make_report("Verified")
    decision = make_decision(report, "Verified")

    result = build_notifications([report], [decision], [], now=NOW)

    assert len(result) == 1
    assert result[0]["title"] == "Report verified"
    assert result[0]["kind"] == "moderation"
    assert "Evidence reviewed by moderator." in result[0]["message"]


def test_dispute_notifications_for_pending_and_resolved():
    report = make_report("Disputed")
    pending = make_dispute(report, "Pending", "Dispute")
    resolved = make_dispute(report, "Rejected", "Appeal")

    result = build_notifications([report], [], [pending, resolved], now=NOW)
    titles = [item["title"] for item in result]

    assert "Your dispute is under review" in titles
    assert "Your appeal was rejected" in titles
    assert "Report under dispute" in titles


def test_notifications_are_sorted_newest_first():
    old_report = make_report("Unverified", days_ago=10)
    new_report = make_report("Unverified", days_ago=1)

    result = build_notifications([old_report, new_report], [], [], now=NOW)

    assert result[0]["report_id"] == str(new_report.id)
    assert result[1]["report_id"] == str(old_report.id)


def test_moderator_queue_notifications():
    result = build_notifications(
        [], [], [], {"reports": 3, "disputes": 1}, now=NOW
    )
    titles = [item["title"] for item in result]

    assert "Reports awaiting review" in titles
    assert "Disputes awaiting review" in titles


def test_moderator_queue_hidden_when_empty():
    result = build_notifications(
        [], [], [], {"reports": 0, "disputes": 0}, now=NOW
    )

    assert result == []


def test_notifications_are_limited():
    reports = [make_report("Unverified", days_ago=i) for i in range(60)]

    result = build_notifications(reports, [], [], now=NOW)

    assert len(result) == MAX_NOTIFICATIONS


# ---------------- endpoints ----------------

def make_db(reports=None, disputes=None, decisions=None,
            votes=0, decisions_made=0, pending_reports=0,
            pending_disputes=0):
    db = MagicMock()

    def query(model):
        q = MagicMock()

        if model is ScamReport:
            q.filter.return_value.order_by.return_value.all.return_value = (
                reports or []
            )
            q.filter.return_value.count.return_value = pending_reports
        elif model is Dispute:
            q.filter.return_value.order_by.return_value.all.return_value = (
                disputes or []
            )
            q.filter.return_value.count.return_value = pending_disputes
        elif model is VerificationVote:
            q.filter.return_value.count.return_value = votes
        elif model is ModerationDecision:
            q.filter.return_value.order_by.return_value.all.return_value = (
                decisions or []
            )
            q.filter.return_value.count.return_value = decisions_made
        else:
            raise AssertionError("Unexpected database query")

        return q

    db.query.side_effect = query
    return db


def make_user(role="user"):
    return SimpleNamespace(
        id=uuid4(),
        full_name="Test Person",
        email="test@example.com",
        role=role,
        created_at=NOW,
    )


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(
        user_profile,
        "calculate_reporter_trust",
        lambda user_id, db: ReporterTrustResponse(
            trust_score=60.0,
            total_reports=1,
            verified_reports=0,
            dismissed_reports=0,
            pending_reports=1,
        ),
    )

    state = SimpleNamespace(client=None)

    def configure(db, user):
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_current_user] = lambda: user
        state.client = TestClient(app)
        return state.client

    yield configure

    app.dependency_overrides.clear()
    if state.client:
        state.client.close()


def test_profile_summary_for_regular_user(api):
    report = make_report("Unverified")
    client = api(make_db(reports=[report], votes=4), make_user("user"))

    response = client.get("/profile/me")

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["full_name"] == "Test Person"
    assert body["user"]["role"] == "user"
    assert body["trust"]["trust_score"] == 60.0
    assert body["votes_cast"] == 4
    assert len(body["reports"]) == 1
    assert body["disputes"] == []
    assert body["moderator"] is None


def test_profile_summary_for_moderator_includes_stats(api):
    client = api(
        make_db(decisions_made=7, pending_reports=3, pending_disputes=2),
        make_user("moderator"),
    )

    response = client.get("/profile/me")

    assert response.status_code == 200
    assert response.json()["moderator"] == {
        "decisions_made": 7,
        "pending_reports": 3,
        "pending_disputes": 2,
    }


def test_guest_cannot_view_profile(api):
    api(make_db(), make_user())
    app.dependency_overrides.pop(get_current_user)

    response = TestClient(app).get("/profile/me")

    assert response.status_code == 401


def test_notifications_endpoint_returns_items(api):
    report = make_report("Verified")
    decision = make_decision(report, "Verified")
    client = api(
        make_db(reports=[report], decisions=[decision]), make_user("user")
    )

    response = client.get("/profile/notifications")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["notifications"][0]["title"] == "Report verified"


def test_notifications_endpoint_empty_for_new_user(api):
    client = api(make_db(), make_user("user"))

    response = client.get("/profile/notifications")

    assert response.status_code == 200
    assert response.json() == {"total": 0, "notifications": []}


def test_guest_cannot_view_notifications(api):
    api(make_db(), make_user())
    app.dependency_overrides.pop(get_current_user)

    response = TestClient(app).get("/profile/notifications")

    assert response.status_code == 401