"""Tests for the Universal Search endpoint.

The database search is replaced by a fake, so no database is needed.

Run from the backend folder:
    python -m pytest -v
"""

import os
from datetime import datetime, timezone
from types import SimpleNamespace

# Dummy values so these tests do not need a real .env or database.
for _key, _value in {
    "DB_USER": "test",
    "DB_PASSWORD": "test",
    "DB_HOST": "localhost",
    "DB_PORT": "5432",
    "DB_NAME": "test",
}.items():
    os.environ.setdefault(_key, _value)

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

import search as search_module
from database import get_db
from entity_utils import normalize


def make_report(**overrides):
    data = {
        "id": "11111111-1111-1111-1111-111111111111",
        "scam_type": "Fake online shopping / E-commerce",
        "platform": "Facebook",
        "suspicious_identifier": "01911-222333",
        "description": "Paid in advance but never received the product.",
        "amount_bdt": 1500.0,
        "incident_date": "2026-11-01",
        "status": "Unverified",
        "created_at": datetime(2026, 11, 2, tzinfo=timezone.utc),
    }
    data.update(overrides)
    return SimpleNamespace(**data)


class FakeSession:
    def rollback(self):
        pass


def make_client(monkeypatch, result=None, error=False):
    def fake_search_reports(db, query):
        if error:
            raise SQLAlchemyError("database is down")
        return result or {"entities": [], "reports": []}

    monkeypatch.setattr(search_module, "search_reports", fake_search_reports)

    app = FastAPI()
    app.include_router(search_module.router)
    app.dependency_overrides[get_db] = lambda: FakeSession()
    return TestClient(app)


def test_normalize_is_shared_with_entity_utils():
    assert normalize("+8801700000000") == "01700000000"


def test_empty_query_returns_empty_lists(monkeypatch):
    data = make_client(monkeypatch).get("/search?q=").json()
    assert data["results"] == []
    assert data["entities"] == []


def test_demo_record_found_with_international_format(monkeypatch):
    data = make_client(monkeypatch).get("/search?q=%2B8801700000000").json()
    assert len(data["results"]) == 1
    assert data["results"][0]["source"] == "demo"
    assert data["results"][0]["match_type"] == "exact"


def test_community_report_and_entity_summary_returned(monkeypatch):
    result = {
        "entities": [
            {
                "id": "e1",
                "type": "number",
                "value": "01911-222333",
                "match_type": "exact",
                "report_count": 1,
                "status_counts": {"Unverified": 1},
            }
        ],
        "reports": [{"report": make_report(), "match_type": "exact"}],
    }
    data = make_client(monkeypatch, result).get("/search?q=01911222333").json()

    assert len(data["entities"]) == 1
    assert data["entities"][0]["report_count"] == 1

    card = data["results"][0]
    assert card["source"] == "community"
    assert card["status"] == "Unverified"
    assert card["platform"] == "Facebook"
    assert card["match_type"] == "exact"


def test_no_match_returns_empty_lists(monkeypatch):
    data = make_client(monkeypatch).get("/search?q=nothing-here").json()
    assert data["results"] == []
    assert data["entities"] == []


def test_database_error_still_returns_demo_results(monkeypatch):
    data = make_client(monkeypatch, error=True).get("/search?q=fake-lottery").json()
    assert data["database_available"] is False
    assert len(data["results"]) == 1