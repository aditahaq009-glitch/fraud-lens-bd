"""Database side of campaigns, graph and alerts."""

from typing import Any, Dict, List, Tuple

from sqlalchemy.orm import Session

from models import ScamReport
from entity_models import ScamEntity, ReportEntity
from entity_service import index_reports


def load_data(db: Session) -> Tuple[List[dict], Dict[str, dict], List[tuple]]:
    """Read reports, entities and their links as plain data."""
    index_reports(db)

    reports = [
        {
            "id": str(report.id),
            "scam_type": report.scam_type,
            "platform": report.platform,
            "status": report.status,
            "created_at": report.created_at,
            "identifier": report.suspicious_identifier,
        }
        for report in db.query(ScamReport).all()
    ]

    entities = {
        str(entity.id): {
            "type": entity.entity_type,
            "value": entity.entity_value,
        }
        for entity in db.query(ScamEntity).all()
    }

    links = [
        (str(report_id), str(entity_id))
        for report_id, entity_id in db.query(
            ReportEntity.report_id, ReportEntity.entity_id
        ).all()
    ]

    return reports, entities, links