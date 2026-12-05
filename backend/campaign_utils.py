"""Pure helpers for campaign clustering, graph data and early-warning alerts.

No database code lives here, so everything can be tested with plain data.

Input shapes (all values are plain strings / dicts):
    reports : [{"id", "scam_type", "platform", "status", "created_at",
                "identifier"}]
    entities: {entity_id: {"type", "value"}}
    links   : [(report_id, entity_id)]
"""

import hashlib
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

# ---- Alert rule thresholds (change here to tune the early warnings) ----
ENTITY_ALERT_THRESHOLD = 3     # same number/domain/page in this many reports
SURGE_THRESHOLD = 3            # reports of one scam type ...
SURGE_DAYS = 7                 # ... within this many days
CAMPAIGN_ALERT_THRESHOLD = 3   # reports connected in one campaign ...
CAMPAIGN_MIN_ENTITIES = 3      # ... through at least this many entities
HIGH_REPORT_COUNT = 5          # this many reports (or more) = high severity

TYPE_LABELS = {
    "number": "phone / wallet number",
    "domain": "website",
    "name": "seller / page name",
}
TYPE_ORDER = {"number": 0, "domain": 1, "name": 2}


def _aware(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def risk_level(report_count: int) -> str:
    """Level based only on how many community reports are connected.

    This is NOT proof of fraud: all reports are unverified claims.
    """
    if report_count >= HIGH_REPORT_COUNT:
        return "High"
    if report_count >= 3:
        return "Medium"
    return "Low"


def _status_text(statuses: Counter) -> str:
    return ", ".join(
        f"{count} {status.lower()}" for status, count in statuses.most_common()
    )


def _entity_reports(reports, entities, links) -> Dict[str, List[str]]:
    """entity_id -> list of report ids that mention it."""
    known = {r["id"] for r in reports}
    result: Dict[str, List[str]] = defaultdict(list)
    for report_id, entity_id in links:
        if report_id in known and entity_id in entities:
            if report_id not in result[entity_id]:
                result[entity_id].append(report_id)
    return result


def build_campaigns(reports, entities, links) -> List[Dict[str, Any]]:
    """Group reports that share at least one entity (connected groups).

    A campaign has two or more reports. Returns campaigns with the biggest
    first.
    """
    report_map = {r["id"]: r for r in reports}
    entity_reports = _entity_reports(reports, entities, links)

    # Union-find over reports
    parent = {rid: rid for rid in report_map}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for report_ids in entity_reports.values():
        for other in report_ids[1:]:
            root_a, root_b = find(report_ids[0]), find(other)
            if root_a != root_b:
                parent[root_b] = root_a

    groups: Dict[str, List[str]] = defaultdict(list)
    for rid in report_map:
        groups[find(rid)].append(rid)

    campaigns = []
    for members in groups.values():
        if len(members) < 2:
            continue

        member_set = set(members)
        report_ids = sorted(members)

        entity_ids = [
            eid for eid, rids in entity_reports.items()
            if member_set.intersection(rids)
        ]

        def sort_key(eid):
            info = entities[eid]
            return (
                -len(entity_reports[eid]),
                TYPE_ORDER.get(info["type"], 9),
                info["value"].lower(),
            )

        entity_ids.sort(key=sort_key)
        top_entity = entities[entity_ids[0]]["value"] if entity_ids else "?"

        created = [
            _aware(report_map[rid]["created_at"]) for rid in report_ids
            if report_map[rid]["created_at"] is not None
        ]

        campaigns.append(
            {
                "id": hashlib.sha1(",".join(report_ids).encode()).hexdigest()[:8],
                "name": f"Campaign around {top_entity}",
                "report_count": len(report_ids),
                "entity_count": len(entity_ids),
                "risk_level": risk_level(len(report_ids)),
                "status_counts": dict(
                    Counter(report_map[r]["status"] for r in report_ids)
                ),
                "scam_types": dict(
                    Counter(report_map[r]["scam_type"] for r in report_ids)
                ),
                "platforms": dict(
                    Counter(report_map[r]["platform"] for r in report_ids)
                ),
                "first_reported": min(created).isoformat() if created else None,
                "last_reported": max(created).isoformat() if created else None,
                "report_ids": report_ids,
                "entity_ids": entity_ids,
            }
        )

    campaigns.sort(
        key=lambda c: (-c["report_count"], c["last_reported"] or ""),
    )
    return campaigns


def build_graph(
    campaigns, reports, entities, links
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Return (nodes, edges) in the format Cytoscape.js expects."""
    report_map = {r["id"]: r for r in reports}
    entity_reports = _entity_reports(reports, entities, links)

    nodes, edges = [], []

    for campaign in campaigns:
        members = set(campaign["report_ids"])

        for rid in campaign["report_ids"]:
            report = report_map[rid]
            created = _aware(report["created_at"])
            nodes.append(
                {
                    "data": {
                        "id": f"r-{rid}",
                        "label": "Report " + rid[:6],
                        "kind": "report",
                        "status": report["status"],
                        "scam_type": report["scam_type"],
                        "platform": report["platform"],
                        "identifier": report["identifier"],
                        "created_at": created.isoformat() if created else None,
                        "campaign_id": campaign["id"],
                    }
                }
            )

        for eid in campaign["entity_ids"]:
            info = entities[eid]
            value = info["value"]
            nodes.append(
                {
                    "data": {
                        "id": f"e-{eid}",
                        "label": value if len(value) <= 26 else value[:25] + "…",
                        "kind": "entity",
                        "type": info["type"],
                        "value": value,
                        "report_count": len(entity_reports[eid]),
                        "campaign_id": campaign["id"],
                    }
                }
            )
            for rid in entity_reports[eid]:
                if rid in members:
                    edges.append(
                        {
                            "data": {
                                "id": f"l-{rid}-{eid}",
                                "source": f"r-{rid}",
                                "target": f"e-{eid}",
                            }
                        }
                    )

    return nodes, edges


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "other"


def build_alerts(
    reports, entities, links, campaigns, now: Optional[datetime] = None
) -> List[Dict[str, Any]]:
    """Apply the threshold rules and return alerts (highest severity first).

    Messages only describe community reports. They never call anyone a
    proven fraudster.
    """
    now = _aware(now) if now else datetime.now(timezone.utc)
    report_map = {r["id"]: r for r in reports}
    entity_reports = _entity_reports(reports, entities, links)

    alerts: List[Dict[str, Any]] = []

    # Rule 1: the same number / website / page appears in many reports
    for eid, rids in entity_reports.items():
        count = len(rids)
        if count < ENTITY_ALERT_THRESHOLD:
            continue

        info = entities[eid]
        statuses = Counter(report_map[r]["status"] for r in rids)
        latest = max(_aware(report_map[r]["created_at"]) for r in rids)

        alerts.append(
            {
                "id": f"entity-{eid}",
                "rule": "entity_threshold",
                "severity": "high" if count >= HIGH_REPORT_COUNT else "medium",
                "title": f"{count} reports mention the same "
                         f"{TYPE_LABELS.get(info['type'], 'item')}",
                "message": f"{info['value']} appears in {count} community "
                           f"reports ({_status_text(statuses)}). Reports are "
                           "unverified claims, so check carefully before "
                           "paying or sharing information.",
                "subject": info["value"],
                "report_count": count,
                "created_at": latest.isoformat(),
            }
        )

    # Rule 2: a sudden rise in one scam type
    since = now - timedelta(days=SURGE_DAYS)
    recent_by_type: Dict[str, List[datetime]] = defaultdict(list)
    for report in reports:
        created = _aware(report["created_at"])
        if created and created >= since:
            recent_by_type[report["scam_type"]].append(created)

    for scam_type, dates in recent_by_type.items():
        if len(dates) < SURGE_THRESHOLD:
            continue

        alerts.append(
            {
                "id": f"surge-{_slug(scam_type)}",
                "rule": "category_surge",
                "severity": "high" if len(dates) >= HIGH_REPORT_COUNT else "medium",
                "title": f"Rise in “{scam_type}” reports",
                "message": f"{len(dates)} reports of this scam type were "
                           f"submitted in the last {SURGE_DAYS} days. "
                           "Be extra careful with similar offers.",
                "subject": scam_type,
                "report_count": len(dates),
                "created_at": max(dates).isoformat(),
            }
        )

    # Rule 3: a campaign connecting many reports through several entities
    for campaign in campaigns:
        if (
            campaign["report_count"] >= CAMPAIGN_ALERT_THRESHOLD
            and campaign["entity_count"] >= CAMPAIGN_MIN_ENTITIES
        ):
            alerts.append(
                {
                    "id": f"campaign-{campaign['id']}",
                    "rule": "campaign_detected",
                    "severity": "high" if campaign["risk_level"] == "High" else "medium",
                    "title": "Possible scam campaign detected",
                    "message": f"{campaign['report_count']} reports are "
                               f"connected through {campaign['entity_count']} "
                               "shared numbers, websites or page names. "
                               "This is based on community reports and is "
                               "not proof of fraud.",
                    "subject": campaign["name"],
                    "report_count": campaign["report_count"],
                    "created_at": campaign["last_reported"],
                }
            )

    severity_rank = {"high": 0, "medium": 1, "low": 2}
    alerts.sort(key=lambda a: a["created_at"] or "", reverse=True)
    alerts.sort(key=lambda a: severity_rank[a["severity"]])
    return alerts