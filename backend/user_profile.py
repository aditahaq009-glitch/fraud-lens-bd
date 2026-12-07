"""Profile summary and in-app notifications for the logged-in user.

Everything is read from existing tables, so no migration is needed.
Registered through search.py (like campaigns.py) so main.py stays untouched.
"""

from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from auth import get_current_user
from auth_models import User
from auth_schemas import UserResponse
from database import get_db
from dispute_models import Dispute
from models import ScamReport, VerificationVote
from moderation import calculate_reporter_trust
from moderation_models import ModerationDecision
from schemas import DisputeResponse, ReportResponse
from user_profile_utils import build_notifications

router = APIRouter(prefix="/profile", tags=["Profile"])


def _my_reports(db: Session, user: User):
    return (
        db.query(ScamReport)
        .filter(ScamReport.user_id == user.id)
        .order_by(ScamReport.created_at.desc())
        .all()
    )


def _my_disputes(db: Session, user: User):
    return (
        db.query(Dispute)
        .filter(Dispute.user_id == user.id)
        .order_by(Dispute.created_at.desc())
        .all()
    )


@router.get("/me")
def get_profile_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    reports = _my_reports(db, current_user)
    disputes = _my_disputes(db, current_user)

    votes_cast = (
        db.query(VerificationVote)
        .filter(VerificationVote.user_id == current_user.id)
        .count()
    )

    trust = calculate_reporter_trust(current_user.id, db)

    moderator_stats = None
    if current_user.role == "moderator":
        moderator_stats = {
            "decisions_made": (
                db.query(ModerationDecision)
                .filter(ModerationDecision.moderator_id == current_user.id)
                .count()
            ),
            "pending_reports": (
                db.query(ScamReport)
                .filter(ScamReport.status == "Unverified")
                .count()
            ),
            "pending_disputes": (
                db.query(Dispute)
                .filter(Dispute.status == "Pending")
                .count()
            ),
        }

    return {
        "user": UserResponse.model_validate(current_user).model_dump(
            mode="json"
        ),
        "trust": trust.model_dump(),
        "votes_cast": votes_cast,
        "reports": [
            ReportResponse.model_validate(r).model_dump(mode="json")
            for r in reports
        ],
        "disputes": [
            DisputeResponse.model_validate(d).model_dump(mode="json")
            for d in disputes
        ],
        "moderator": moderator_stats,
    }


@router.get("/notifications")
def get_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    reports = _my_reports(db, current_user)
    disputes = _my_disputes(db, current_user)

    decisions = []
    report_ids = [report.id for report in reports]
    if report_ids:
        decisions = (
            db.query(ModerationDecision)
            .filter(ModerationDecision.report_id.in_(report_ids))
            .order_by(ModerationDecision.created_at.desc())
            .all()
        )

    moderator_pending = None
    if current_user.role == "moderator":
        moderator_pending = {
            "reports": (
                db.query(ScamReport)
                .filter(ScamReport.status == "Unverified")
                .count()
            ),
            "disputes": (
                db.query(Dispute)
                .filter(Dispute.status == "Pending")
                .count()
            ),
        }

    notifications = build_notifications(
        reports, decisions, disputes, moderator_pending
    )

    return {"total": len(notifications), "notifications": notifications}