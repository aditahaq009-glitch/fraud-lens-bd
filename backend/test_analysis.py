"""Tests for the Scam Analysis endpoint (issue #5).

Run from the backend folder:
    python -m pytest -v
"""
import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-pytest-only")
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import CHAR, TypeDecorator

from analysis import analyze_text, router
from analysis_models import AnalysisRecord
from auth_models import User
from auth_utils import create_access_token, get_password_hash
from database import Base, get_db

SCAM_TEXT = (
    "Your bKash account will be blocked. "
    "Send your OTP and PIN immediately: http://bit.ly/verify"
)
SAFE_TEXT = "Hi, the meeting is moved to 5 pm tomorrow. Please bring the notes."


class _SQLiteUUID(TypeDecorator):
    impl = CHAR(36)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return str(value) if value is not None else None

    def process_result_value(self, value, dialect):
        return uuid.UUID(value) if value is not None else None


def _adapt_uuid_columns_for_sqlite() -> None:
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, PG_UUID):
                col.type = _SQLiteUUID()


_adapt_uuid_columns_for_sqlite()

_test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
Base.metadata.create_all(bind=_test_engine)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_test_engine)


def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


# A small test app with only the analysis router and an in-memory SQLite DB.
app = FastAPI()
app.include_router(router)
app.dependency_overrides[get_db] = _override_get_db
client = TestClient(app)


def _create_test_user_and_token(email: str = "historytest@example.com") -> str:
    db = TestingSessionLocal()
    try:
        user = User(
            full_name="Test User",
            email=email,
            hashed_password=get_password_hash("secret123"),
            role="user",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return create_access_token(str(user.id), user.role)
    finally:
        db.close()


# ---------- Rule logic: analyze_text ----------

def test_scam_text_is_high_risk():
    result = analyze_text(SCAM_TEXT)
    assert result["risk_level"] == "High"
    assert result["risk_score"] >= 60
    assert result["category"] == "Mobile banking scam"
    assert len(result["indicators"]) > 0


def test_safe_text_is_low_risk():
    result = analyze_text(SAFE_TEXT)
    assert result["risk_score"] == 0
    assert result["risk_level"] == "Low"
    assert result["category"] == "No clear scam pattern"
    assert result["indicators"] == []


def test_score_never_goes_above_100():
    text = (
        "You have won a lottery prize! Send money now, share your OTP and PIN "
        "urgently. Call customer care: http://bit.ly/claim"
    )
    result = analyze_text(text)
    assert result["risk_score"] == 100
    assert result["risk_level"] == "High"


def test_next_steps_are_given_for_every_level():
    for text in (SCAM_TEXT, SAFE_TEXT):
        result = analyze_text(text)
        assert len(result["next_steps"]) > 0


# ---------- Job scam rule (the fix from the teammate review) ----------

def test_bangla_job_word_alone_is_not_flagged():
    # "We have a job opening, send your CV"
    result = analyze_text("আমাদের কোম্পানিতে চাকরি আছে, CV পাঠান")
    assert result["risk_score"] == 0
    assert result["risk_level"] == "Low"
    assert result["indicators"] == []


def test_bangla_job_with_registration_fee_is_flagged():
    # "To get the job, pay a 2000 taka registration fee"
    result = analyze_text("চাকরি পেতে ২০০০ টাকা রেজিস্ট্রেশন ফি দিন")
    assert result["category"] == "Job offer scam"
    assert result["risk_score"] >= 30
    labels = [item["label"] for item in result["indicators"]]
    assert "Job offer asking for a fee or advance payment" in labels


def test_bangla_unrealistic_earnings_is_flagged():
    # "Earn from home, 5000 taka every day"
    result = analyze_text("ঘরে বসে আয় করুন, দৈনিক ৫০০০ টাকা")
    assert result["category"] == "Job offer scam"
    labels = [item["label"] for item in result["indicators"]]
    assert "Job offer with unrealistic earnings" in labels


def test_english_job_with_fee_is_flagged():
    result = analyze_text(
        "Job offer! Pay the registration fee today to get your joining letter."
    )
    assert result["category"] == "Job offer scam"
    assert result["risk_score"] >= 30


def test_fee_without_job_word_is_not_a_job_scam():
    result = analyze_text("Pay the registration fee for your university form.")
    assert result["category"] != "Job offer scam"
    assert result["risk_score"] == 0


# ---------- API endpoint: POST /analysis & GET /analysis/history ----------

def test_endpoint_returns_result_for_scam_text():
    response = client.post("/analysis", json={"text": SCAM_TEXT})
    assert response.status_code == 200
    data = response.json()
    for key in (
        "risk_score",
        "risk_level",
        "category",
        "indicators",
        "explanation",
        "next_steps",
        "method",
    ):
        assert key in data
    assert data["risk_level"] == "High"


def test_endpoint_returns_low_for_safe_text():
    response = client.post("/analysis", json={"text": SAFE_TEXT})
    assert response.status_code == 200
    assert response.json()["risk_score"] == 0


def test_endpoint_works_with_bangla_text():
    response = client.post(
        "/analysis", json={"text": "চাকরি পেতে ২০০০ টাকা রেজিস্ট্রেশন ফি দিন"}
    )
    assert response.status_code == 200
    assert response.json()["category"] == "Job offer scam"


def test_endpoint_rejects_too_short_text():
    response = client.post("/analysis", json={"text": "hi"})
    assert response.status_code == 422


def test_endpoint_rejects_too_long_text():
    response = client.post("/analysis", json={"text": "a" * 5001})
    assert response.status_code == 422


def test_endpoint_rejects_missing_text():
    response = client.post("/analysis", json={})
    assert response.status_code == 422


def test_suspicious_url_bitly_raises_score():
    safe_response = client.post(
        "/analysis",
        json={"text": "Hello, are we still meeting for lunch today?"},
    )
    assert safe_response.status_code == 200
    base_score = safe_response.json()["risk_score"]

    link_response = client.post(
        "/analysis",
        json={
            "text": "Hello, are we still meeting for lunch today?",
            "suspicious_url": "https://bit.ly/example123",
        },
    )
    assert link_response.status_code == 200
    assert link_response.json()["risk_score"] > base_score


def test_guest_analysis_does_not_save_history():
    db = TestingSessionLocal()
    try:
        db.query(AnalysisRecord).delete()
        db.commit()

        res = client.post("/analysis", json={"text": SCAM_TEXT, "channel": "SMS"})
        assert res.status_code == 200
        assert db.query(AnalysisRecord).count() == 0
    finally:
        db.close()


def test_logged_in_user_analysis_saves_and_returns_history():
    token = _create_test_user_and_token("history-user@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    post_res = client.post(
        "/analysis",
        json={"text": SCAM_TEXT, "channel": "WhatsApp"},
        headers=headers,
    )
    assert post_res.status_code == 200

    hist_res = client.get("/analysis/history", headers=headers)
    assert hist_res.status_code == 200
    items = hist_res.json()
    assert len(items) == 1
    assert items[0]["text"] == SCAM_TEXT
    assert items[0]["channel"] == "WhatsApp"
    assert items[0]["risk_level"] == "High"