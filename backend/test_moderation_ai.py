
import os
from uuid import uuid4
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from moderation_ai import (
    redact_sensitive_data,
    calculate_similarity,
    generate_ai_review,
    detect_suspicious_patterns
)


def test_sensitive_data_redaction():
    text = (
        "Contact test@example.com or 01712345678 "
        "using https://example.com"
    )

    result = redact_sensitive_data(text)

    assert "test@example.com" not in result
    assert "01712345678" not in result
    assert "https://example.com" not in result


def test_identical_report_similarity():
    text = "A suspicious caller requested my banking OTP."

    assert calculate_similarity(text, text) == 100


def test_different_report_similarity():
    result = calculate_similarity(
        "Someone requested my banking OTP.",
        "A product arrived damaged."
    )

    assert result < 85


def test_fallback_without_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    result = generate_ai_review(
        "Someone requested my OTP.",
        "Mobile banking scam",
        "Phone call",
        0, 0, 2
    )

    assert result["method"] == "rule-based fallback"
    assert len(result["concerns"]) == 2


def test_gemini_failure_fallback(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with patch("moderation_ai.genai.Client") as client:
        client.side_effect = Exception("API unavailable")

        result = generate_ai_review(
            "Someone requested my OTP.",
            "Mobile banking scam",
            "Phone call",
            1, 2, 0
        )

    assert result["method"] == "rule-based fallback"


def test_successful_ai_review(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with patch("moderation_ai.genai.Client") as client:
        response = MagicMock()

        response.text = """
        {
            "summary": "The reporter alleges an OTP scam.",
            "contradictions": [],
            "concerns": ["Evidence requires human review."]
        }
        """

        client.return_value.models.generate_content.return_value = response

        result = generate_ai_review(
            "Someone requested my OTP.",
            "Mobile banking scam",
            "Phone call",
            1, 2, 0
        )

    assert result["method"] == "Gemini AI"
    assert len(result["concerns"]) == 1


def test_duplicate_report_detection():
    report = SimpleNamespace(
        id=uuid4(),
        description="A fake banking officer called and requested my OTP.",
        suspicious_identifier="01700000000",
        created_at=datetime.now(timezone.utc),
        status="Unverified"
    )

    duplicate = SimpleNamespace(
        id=uuid4(),
        description=report.description
    )

    db = MagicMock()

    db.query.return_value.filter.return_value.filter.return_value.all.return_value = [
        duplicate
    ]

    db.query.return_value.filter.return_value.count.return_value = 1

    result = detect_suspicious_patterns(report, db)

    assert len(result["duplicate_reports"]) == 1
    assert result["duplicate_reports"][0]["similarity"] == 100
    assert report.status == "Unverified"


def test_reporting_burst_detection():
    report = SimpleNamespace(
        id=uuid4(),
        description="A suspicious caller requested my banking OTP.",
        suspicious_identifier="01700000000",
        created_at=datetime.now(timezone.utc),
        status="Unverified"
    )

    db = MagicMock()

    db.query.return_value.filter.return_value.filter.return_value.all.return_value = []

    db.query.return_value.filter.return_value.count.return_value = 3

    result = detect_suspicious_patterns(report, db)

    assert result["burst_count"] == 3
    assert len(result["flags"]) == 1
    assert report.status == "Unverified"
