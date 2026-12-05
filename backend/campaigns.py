from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_db
from campaign_service import load_data
from campaign_utils import (
    CAMPAIGN_ALERT_THRESHOLD,
    CAMPAIGN_MIN_ENTITIES,
    ENTITY_ALERT_THRESHOLD,
    SURGE_DAYS,
    SURGE_THRESHOLD,
    build_alerts,
    build_campaigns,
    build_graph,
)

router = APIRouter()


@router.get("/campaigns")
def get_campaigns(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Campaigns (reports linked by shared numbers / websites / pages)
    plus graph nodes and edges for Cytoscape.js."""
    try:
        reports, entities, links = load_data(db)
    except SQLAlchemyError:
        db.rollback()
        return {
            "total": 0,
            "campaigns": [],
            "nodes": [],
            "edges": [],
            "database_available": False,
        }

    campaigns = build_campaigns(reports, entities, links)
    nodes, edges = build_graph(campaigns, reports, entities, links)

    return {
        "total": len(campaigns),
        "campaigns": campaigns,
        "nodes": nodes,
        "edges": edges,
        "database_available": True,
    }


@router.get("/alerts")
def get_alerts(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Public community alert feed built from threshold rules."""
    rules = {
        "entity_threshold": ENTITY_ALERT_THRESHOLD,
        "surge_threshold": SURGE_THRESHOLD,
        "surge_days": SURGE_DAYS,
        "campaign_threshold": CAMPAIGN_ALERT_THRESHOLD,
        "campaign_min_entities": CAMPAIGN_MIN_ENTITIES,
    }

    try:
        reports, entities, links = load_data(db)
    except SQLAlchemyError:
        db.rollback()
        return {
            "total": 0,
            "alerts": [],
            "rules": rules,
            "database_available": False,
        }

    campaigns = build_campaigns(reports, entities, links)
    alerts = build_alerts(reports, entities, links, campaigns)

    return {
        "total": len(alerts),
        "alerts": alerts,
        "rules": rules,
        "database_available": True,
    }