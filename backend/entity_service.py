"""Database side of ScamEntity indexing and search."""

from collections import Counter
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from models import ScamReport
from entity_models import ScamEntity, ReportEntity
from entity_utils import (
    MATCH_RANK,
    classify_entity,
    extract_entities,
    match_kind,
    normalize_entity,
)


def index_reports(db: Session) -> None:
    """Create ScamEntity rows for reports that are not indexed yet.

    Safe to call many times: reports that already have entity links are
    skipped, and an entity is created only once.
    """
    linked_ids = {
        row[0] for row in db.query(ReportEntity.report_id).distinct().all()
    }

    changed = False

    for report in db.query(ScamReport).all():
        if report.id in linked_ids:
            continue

        for entity_type, raw, normalized in extract_entities(
            report.suspicious_identifier, report.description
        ):
            entity = (
                db.query(ScamEntity)
                .filter(
                    ScamEntity.entity_type == entity_type,
                    ScamEntity.normalized_value == normalized,
                )
                .first()
            )

            if entity is None:
                entity = ScamEntity(
                    entity_type=entity_type,
                    entity_value=raw,
                    normalized_value=normalized,
                )
                db.add(entity)
                db.flush()

            db.add(ReportEntity(report_id=report.id, entity_id=entity.id))
            changed = True

    if changed:
        db.commit()


def search_reports(db: Session, query: str) -> Dict[str, List[Any]]:
    """Find matching entities and the reports linked to them.

    Returns {"entities": [...], "reports": [{"report": ScamReport,
    "match_type": str}, ...]} with the best matches first.
    """
    index_reports(db)

    query_type = classify_entity(query)
    query_norm = normalize_entity(query, query_type)

    # 1) Which entities match the query?
    matched = {}
    for entity in db.query(ScamEntity).all():
        kind = match_kind(
            query, query_type, query_norm,
            entity.entity_type, entity.normalized_value,
        )
        if kind:
            matched[entity.id] = (entity, kind)

    # 2) Which reports mention those entities?
    report_kind: Dict[Any, str] = {}
    status_counts: Dict[Any, Counter] = {eid: Counter() for eid in matched}

    if matched:
        rows = (
            db.query(ReportEntity.report_id, ReportEntity.entity_id,
                     ScamReport.status)
            .join(ScamReport, ScamReport.id == ReportEntity.report_id)
            .filter(ReportEntity.entity_id.in_(list(matched.keys())))
            .all()
        )

        for report_id, entity_id, status in rows:
            status_counts[entity_id][status] += 1
            kind = matched[entity_id][1]
            current = report_kind.get(report_id)
            if current is None or MATCH_RANK[kind] < MATCH_RANK[current]:
                report_kind[report_id] = kind

    # 3) Keyword search in category / platform / description (not for numbers)
    needle = query.strip().lower()
    all_reports = db.query(ScamReport).order_by(
        ScamReport.created_at.desc()
    ).all()

    if query_type != "number" and len(needle) >= 3:
        for report in all_reports:
            if report.id in report_kind:
                continue
            haystack = " ".join(
                [report.scam_type or "", report.platform or "",
                 report.description or ""]
            ).lower()
            if needle in haystack:
                report_kind[report.id] = "keyword"

    reports = [
        {"report": report, "match_type": report_kind[report.id]}
        for report in all_reports
        if report.id in report_kind
    ]
    reports.sort(key=lambda item: MATCH_RANK[item["match_type"]])

    entities = [
        {
            "id": str(entity.id),
            "type": entity.entity_type,
            "value": entity.entity_value,
            "match_type": kind,
            "report_count": sum(status_counts[entity.id].values()),
            "status_counts": dict(status_counts[entity.id]),
        }
        for entity, kind in sorted(
            matched.values(), key=lambda pair: MATCH_RANK[pair[1]]
        )
    ]

    return {"entities": entities, "reports": reports}