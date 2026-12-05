"""Tests for campaign clustering, graph data and alert rules.

Run from the backend folder:
    python -m pytest -v
"""

import os
from datetime import datetime, timedelta, timezone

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

import campaigns as campaigns_module
from database import get_db
from campaign_utils import (
    build_alerts,
    build_campaigns,
    build_graph,
    risk_level,
)

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)


def rep(number, scam_type="Fake online shopping / E-commerce",
        days_ago=1, status="Unverified"):
    return {
        "id": f"report-{number:04d}",
        "scam_type": scam_type,
        "platform": "Facebook",
        "status": status,
        "created_at": NOW - timedelta(days=days_ago),
        "identifier": f"id-{number}",
    }


def ent(entity_id, value, entity_type="number"):
    return {entity_id: {"type": entity_type, "value": value}}


def link(report_number, entity_id):
    return (f"report-{report_number:04d}", entity_id)


# ---------- risk level ----------

def test_risk_level_depends_only_on_report_count():
    assert risk_level(2) == "Low"
    assert risk_level(3) == "Medium"
    assert risk_level(5) == "High"


# ---------- campaigns ----------

def test_two_reports_sharing_a_number_form_one_campaign():
    reports = [rep(1), rep(2)]
    entities = ent("e1", "01711112222")
    links = [link(1, "e1"), link(2, "e1")]

    campaigns = build_campaigns(reports, entities, links)

    assert len(campaigns) == 1
    assert campaigns[0]["report_count"] == 2
    assert campaigns[0]["entity_count"] == 1
    assert campaigns[0]["risk_level"] == "Low"
    assert campaigns[0]["name"] == "Campaign around 01711112222"


def test_campaign_links_reports_through_a_chain_of_entities():
    # report 1 and 2 share e1, report 2 and 3 share e2 -> one campaign
    reports = [rep(1), rep(2), rep(3)]
    entities = {**ent("e1", "01711112222"), **ent("e2", "trendy-gadgets.com", "domain")}
    links = [link(1, "e1"), link(2, "e1"), link(2, "e2"), link(3, "e2")]

    campaigns = build_campaigns(reports, entities, links)

    assert len(campaigns) == 1
    assert campaigns[0]["report_count"] == 3
    assert campaigns[0]["entity_count"] == 2


def test_unrelated_reports_are_separate_and_singles_are_ignored():
    reports = [rep(1), rep(2), rep(3), rep(4), rep(5)]
    entities = {**ent("e1", "01711112222"), **ent("e2", "01811113333"), **ent("e3", "01911114444")}
    links = [link(1, "e1"), link(2, "e1"), link(3, "e2"), link(4, "e2"), link(5, "e3")]

    campaigns = build_campaigns(reports, entities, links)

    assert len(campaigns) == 2  # report 5 is alone, so no campaign
    assert sorted(c["report_count"] for c in campaigns) == [2, 2]


def test_campaign_id_is_stable():
    reports = [rep(1), rep(2)]
    entities = ent("e1", "01711112222")
    links = [link(1, "e1"), link(2, "e1")]

    first = build_campaigns(reports, entities, links)[0]["id"]
    second = build_campaigns(list(reversed(reports)), entities, list(reversed(links)))[0]["id"]

    assert first == second


def test_no_links_means_no_campaigns():
    assert build_campaigns([rep(1), rep(2)], {}, []) == []


# ---------- graph ----------

def test_graph_has_report_and_entity_nodes_and_valid_edges():
    reports = [rep(1), rep(2)]
    entities = ent("e1", "01711112222")
    links = [link(1, "e1"), link(2, "e1")]

    campaigns = build_campaigns(reports, entities, links)
    nodes, edges = build_graph(campaigns, reports, entities, links)

    kinds = sorted(node["data"]["kind"] for node in nodes)
    assert kinds == ["entity", "report", "report"]
    assert len(edges) == 2

    ids = {node["data"]["id"] for node in nodes}
    for edge in edges:
        assert edge["data"]["source"] in ids
        assert edge["data"]["target"] in ids


def test_graph_entity_node_shows_report_count():
    reports = [rep(1), rep(2)]
    entities = ent("e1", "01711112222")
    links = [link(1, "e1"), link(2, "e1")]

    campaigns = build_campaigns(reports, entities, links)
    nodes, _ = build_graph(campaigns, reports, entities, links)

    entity_node = [n for n in nodes if n["data"]["kind"] == "entity"][0]
    assert entity_node["data"]["report_count"] == 2


# ---------- alerts ----------

def test_entity_alert_needs_three_reports():
    entities = ent("e1", "01711112222")

    two = [rep(1), rep(2)]
    links = [link(1, "e1"), link(2, "e1")]
    assert build_alerts(two, entities, links, build_campaigns(two, entities, links), NOW) == []

    three = [rep(1), rep(2), rep(3)]
    links = [link(1, "e1"), link(2, "e1"), link(3, "e1")]
    alerts = build_alerts(three, entities, links, build_campaigns(three, entities, links), NOW)
    entity_alerts = [a for a in alerts if a["rule"] == "entity_threshold"]

    assert len(entity_alerts) == 1
    assert entity_alerts[0]["severity"] == "medium"
    assert entity_alerts[0]["report_count"] == 3


def test_entity_alert_is_high_with_five_reports():
    reports = [rep(n) for n in range(1, 6)]
    entities = ent("e1", "01711112222")
    links = [link(n, "e1") for n in range(1, 6)]

    alerts = build_alerts(reports, entities, links, build_campaigns(reports, entities, links), NOW)
    entity_alert = [a for a in alerts if a["rule"] == "entity_threshold"][0]

    assert entity_alert["severity"] == "high"


def test_surge_alert_counts_only_recent_reports():
    recent = [rep(n, days_ago=2) for n in range(1, 4)]
    assert any(a["rule"] == "category_surge" for a in build_alerts(recent, {}, [], [], NOW))

    old = [rep(n, days_ago=20) for n in range(1, 4)]
    assert build_alerts(old, {}, [], [], NOW) == []


def test_surge_alert_is_per_scam_type():
    reports = [
        rep(1, "Fake job / Recruitment offer"),
        rep(2, "Fake online shopping / E-commerce"),
        rep(3, "Phishing / Suspicious links"),
    ]
    assert build_alerts(reports, {}, [], [], NOW) == []


def test_campaign_alert_needs_enough_reports_and_entities():
    reports = [rep(1), rep(2), rep(3)]
    entities = {
        **ent("e1", "01711112222"),
        **ent("e2", "trendy-gadgets.com", "domain"),
        **ent("e3", "Trendy Gadgets BD", "name"),
    }
    links = [link(1, "e1"), link(2, "e1"), link(2, "e2"), link(3, "e2"), link(3, "e3")]

    campaigns = build_campaigns(reports, entities, links)
    alerts = build_alerts(reports, entities, links, campaigns, NOW)

    assert any(a["rule"] == "campaign_detected" for a in alerts)

    # only 2 entities -> no campaign alert
    entities_two = {k: v for k, v in entities.items() if k != "e3"}
    links_two = [l for l in links if l[1] != "e3"]
    campaigns_two = build_campaigns(reports, entities_two, links_two)
    alerts_two = build_alerts(reports, entities_two, links_two, campaigns_two, NOW)
    assert not any(a["rule"] == "campaign_detected" for a in alerts_two)


def test_alerts_sorted_high_severity_first():
    reports = [rep(n) for n in range(1, 6)] + [
        rep(10, "Fake job / Recruitment offer"),
        rep(11, "Fake job / Recruitment offer"),
        rep(12, "Fake job / Recruitment offer"),
    ]
    entities = ent("e1", "01711112222")
    links = [link(n, "e1") for n in range(1, 6)]

    alerts = build_alerts(reports, entities, links, build_campaigns(reports, entities, links), NOW)
    severities = [a["severity"] for a in alerts]

    assert severities == sorted(severities, key=lambda s: {"high": 0, "medium": 1}[s])
    assert severities[0] == "high"


def test_alert_wording_never_calls_anyone_a_fraudster():
    reports = [rep(n) for n in range(1, 6)]
    entities = ent("e1", "01711112222")
    links = [link(n, "e1") for n in range(1, 6)]

    alerts = build_alerts(reports, entities, links, build_campaigns(reports, entities, links), NOW)
    text = " ".join(a["title"] + " " + a["message"] for a in alerts).lower()

    assert alerts
    assert "unverified" in text
    for banned in ("fraudster", "scammer", "criminal", "proven"):
        assert banned not in text


# ---------- endpoints (database replaced by fakes) ----------

class FakeSession:
    def rollback(self):
        pass


def make_client(monkeypatch, data=None, error=False):
    def fake_load_data(db):
        if error:
            raise SQLAlchemyError("database is down")
        return data

    monkeypatch.setattr(campaigns_module, "load_data", fake_load_data)

    app = FastAPI()
    app.include_router(campaigns_module.router)
    app.dependency_overrides[get_db] = lambda: FakeSession()
    return TestClient(app)


def sample_data():
    reports = [rep(n) for n in range(1, 4)]
    entities = ent("e1", "01711112222")
    links = [link(n, "e1") for n in range(1, 4)]
    return reports, entities, links


def test_campaigns_endpoint_returns_campaigns_nodes_and_edges(monkeypatch):
    data = make_client(monkeypatch, sample_data()).get("/campaigns").json()

    assert data["total"] == 1
    assert data["campaigns"][0]["report_count"] == 3
    assert len(data["nodes"]) == 4   # 3 reports + 1 entity
    assert len(data["edges"]) == 3
    assert data["database_available"] is True


def test_campaigns_endpoint_with_no_reports(monkeypatch):
    data = make_client(monkeypatch, ([], {}, [])).get("/campaigns").json()
    assert data["total"] == 0
    assert data["nodes"] == []


def test_campaigns_endpoint_survives_database_error(monkeypatch):
    data = make_client(monkeypatch, error=True).get("/campaigns").json()
    assert data["database_available"] is False
    assert data["campaigns"] == []


def test_alerts_endpoint_returns_alerts_and_rules(monkeypatch):
    data = make_client(monkeypatch, sample_data()).get("/alerts").json()

    assert data["total"] >= 1
    assert data["rules"]["entity_threshold"] == 3
    assert data["alerts"][0]["severity"] in ("high", "medium")


def test_alerts_endpoint_survives_database_error(monkeypatch):
    data = make_client(monkeypatch, error=True).get("/alerts").json()
    assert data["database_available"] is False
    assert data["alerts"] == []