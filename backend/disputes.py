from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from auth import get_current_user
from auth_models import User
from models import ScamReport
from evidence_models import Evidence
from dispute_models import Dispute
from schemas import DisputeCreate, DisputeResponse, DisputeResolve
from datetime import datetime, timezone
from moderation_models import ModerationDecision

router = APIRouter(
    prefix="/disputes",
    tags=["Disputes and Appeals"],
)


@router.post(
    "/reports/{report_id}",
    response_model=DisputeResponse,
    status_code=201,
)
def submit_dispute(
    report_id: UUID,
    payload: DisputeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = (
        db.query(ScamReport)
        .filter(ScamReport.id == report_id)
        .with_for_update()
        .first()
    )

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Report not found.",
        )

    reason = payload.reason.strip()

    if len(reason) < 10:
        raise HTTPException(
            status_code=422,
            detail="Reason must contain at least 10 characters.",
        )

    if report.status == "Disputed":
        raise HTTPException(
            status_code=409,
            detail="This report already has an active dispute or appeal.",
        )

    if payload.dispute_type == "Dispute":

        if report.user_id == current_user.id:
            raise HTTPException(
                status_code=403,
                detail="You cannot dispute your own report.",
            )

        if report.status not in ["Verified", "Unverified"]:
            raise HTTPException(
                status_code=409,
                detail="This report cannot currently be disputed.",
            )

    elif payload.dispute_type == "Appeal":

        if report.user_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="Only the original reporter can submit an appeal.",
            )

        if report.status != "Dismissed":
            raise HTTPException(
                status_code=409,
                detail="Only dismissed reports can be appealed.",
            )

    existing_dispute = (
        db.query(Dispute)
        .filter(
            Dispute.report_id == report_id,
            Dispute.status == "Pending",
        )
        .first()
    )

    if existing_dispute:
        raise HTTPException(
            status_code=409,
            detail="An active dispute or appeal already exists.",
        )

    if len(set(payload.evidence_files)) != len(
        payload.evidence_files
    ):
        raise HTTPException(
            status_code=400,
            detail="Duplicate evidence files are not allowed.",
        )

    for filename in payload.evidence_files:

        evidence = (
            db.query(Evidence)
            .filter(Evidence.filename == filename)
            .first()
        )

        if not evidence:
            raise HTTPException(
                status_code=404,
                detail="Evidence file not found.",
            )

        if evidence.user_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="You can only submit your own evidence.",
            )

    dispute = Dispute(
        report_id=report.id,
        user_id=current_user.id,
        dispute_type=payload.dispute_type,
        reason=reason,
        evidence_files=payload.evidence_files,
        previous_report_status=report.status,
        status="Pending",
    )

    try:
        report.status = "Disputed"
        db.add(dispute)
        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(dispute)

    return dispute
@router.post(
    "/{dispute_id}/resolve",
    response_model=DisputeResponse,
)
def resolve_dispute(
    dispute_id: UUID,
    payload: DisputeResolve,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "moderator":
        raise HTTPException(
            status_code=403,
            detail="Moderator access required.",
        )

    dispute = (
        db.query(Dispute)
        .filter(Dispute.id == dispute_id)
        .first()
    )

    if not dispute:
        raise HTTPException(
            status_code=404,
            detail="Dispute not found.",
        )

    report = (
        db.query(ScamReport)
        .filter(ScamReport.id == dispute.report_id)
        .with_for_update()
        .first()
    )

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Associated report not found.",
        )

    db.refresh(dispute)

    if dispute.status != "Pending":
        raise HTTPException(
            status_code=409,
            detail="This dispute has already been resolved.",
        )

    if report.status != "Disputed":
        raise HTTPException(
            status_code=409,
            detail="Report is not currently disputed.",
        )

    if current_user.id in [dispute.user_id, report.user_id]:
        raise HTTPException(
            status_code=403,
            detail="You cannot resolve a dispute involving yourself.",
        )

    reason = payload.reason.strip()

    if len(reason) < 10:
        raise HTTPException(
            status_code=422,
            detail="Resolution reason must contain at least 10 characters.",
        )

    if payload.decision == "Rejected":
        new_status = dispute.previous_report_status

    elif dispute.dispute_type == "Dispute":
        new_status = "Dismissed"

    else:
        new_status = "Unverified"

    audit = ModerationDecision(
        report_id=report.id,
        moderator_id=current_user.id,
        previous_status=report.status,
        new_status=new_status,
        reason=f"{dispute.dispute_type} {payload.decision}: {reason}",
    )

    try:
        report.status = new_status

        dispute.status = payload.decision
        dispute.moderator_id = current_user.id
        dispute.resolution_reason = reason
        dispute.resolved_at = datetime.now(timezone.utc)

        db.add(audit)
        db.commit()

    except Exception:
        db.rollback()
        raise

    db.refresh(dispute)

    return dispute
@router.get(
    "/me",
    response_model=list[DisputeResponse],
)
def get_my_disputes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(Dispute)
        .filter(Dispute.user_id == current_user.id)
        .order_by(Dispute.created_at.desc())
        .all()
    )


@router.get("/pending")
def get_pending_disputes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "moderator":
        raise HTTPException(
            status_code=403,
            detail="Moderator access required.",
        )

    disputes = (
        db.query(Dispute)
        .filter(Dispute.status == "Pending")
        .order_by(Dispute.created_at.asc())
        .all()
    )

    results = []

    for dispute in disputes:
        report = (
            db.query(ScamReport)
            .filter(ScamReport.id == dispute.report_id)
            .first()
        )

        if not report:
            continue

        results.append({
            "id": dispute.id,
            "report_id": report.id,
            "dispute_type": dispute.dispute_type,
            "reason": dispute.reason,
            "status": dispute.status,
            "previous_report_status": dispute.previous_report_status,
            "created_at": dispute.created_at,
            "evidence_count": len(dispute.evidence_files or []),
            "scam_type": report.scam_type,
            "platform": report.platform,
            "description": report.description,
            "suspicious_identifier": report.suspicious_identifier,
            "can_resolve": current_user.id not in [
                dispute.user_id,
                report.user_id,
            ],
        })

    return {
        "total": len(results),
        "disputes": results,
    }


@router.get("/{dispute_id}/evidence")
def get_dispute_evidence(
    dispute_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "moderator":
        raise HTTPException(
            status_code=403,
            detail="Moderator access required.",
        )

    dispute = (
        db.query(Dispute)
        .filter(Dispute.id == dispute_id)
        .first()
    )

    if not dispute:
        raise HTTPException(
            status_code=404,
            detail="Dispute not found.",
        )

    evidence_items = (
        db.query(Evidence)
        .filter(
            Evidence.filename.in_(dispute.evidence_files or []),
            Evidence.user_id == dispute.user_id,
        )
        .all()
    )

    return {
        "dispute_id": dispute.id,
        "evidence": [
            {
                "id": item.id,
                "original_name": item.original_name,
                "content_type": item.content_type,
                "file_size": item.file_size,
            }
            for item in evidence_items
        ],
    }
