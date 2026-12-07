from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_db
from campaigns import router as campaigns_router
from user_profile import router as user_profile_router
from entity_service import search_reports
from entity_utils import normalize

router = APIRouter()

# Campaign graph and alert endpoints (/campaigns, /alerts) are served
# through this router so shared files such as main.py stay untouched.
router.include_router(campaigns_router)
router.include_router(user_profile_router)

# Mock dataset for demonstration (clearly marked as demo data)
MOCK_DATABASE = [
    {
        "id": "1",
        "query": "01700000000",
        "category": "Mobile Banking Scam",
        "status": "Reported Scam (Demo)",
        "details": "Multiple user reports claiming fake bKash PIN reset requests.",
        "source": "demo",
    },
    {
        "id": "2",
        "query": "fake-lottery.com",
        "category": "Phishing Domain",
        "status": "Flagged (Demo)",
        "details": "Reported URL associated with SMS lottery scam links.",
        "source": "demo",
    },
]


def matches(query_norm: str, *fields) -> bool:
    return any(query_norm in normalize(field) for field in fields if field)


@router.get("/search")
def search_registry(
    q: str = "",
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    query_norm = normalize(q)

    # Always return lists, even when the query is empty or nothing matches
    if not query_norm:
        return {
            "query": q,
            "results": [],
            "entities": [],
            "database_available": True,
        }

    # 1) Demo records
    results: List[Dict[str, Any]] = [
        {**item, "match_type": "exact"}
        for item in MOCK_DATABASE
        if matches(query_norm, item["query"], item["category"])
    ]

    # 2) Real community reports (entity index in PostgreSQL)
    entities: List[Dict[str, Any]] = []
    database_available = True

    try:
        found = search_reports(db, q)
    except SQLAlchemyError:
        db.rollback()
        found = {"entities": [], "reports": []}
        database_available = False

    entities = found["entities"]

    for item in found["reports"]:
        report = item["report"]
        results.append(
            {
                "id": str(report.id),
                "query": report.suspicious_identifier
                or "No identifier provided",
                "category": report.scam_type,
                "status": report.status,
                "details": report.description,
                "source": "community",
                "platform": report.platform,
                "amount_bdt": report.amount_bdt,
                "incident_date": report.incident_date,
                "reported_at": (
                    report.created_at.isoformat()
                    if report.created_at
                    else None
                ),
                "match_type": item["match_type"],
            }
        )

    return {
        "query": q,
        "results": results,
        "entities": entities,
        "database_available": database_available,
    }