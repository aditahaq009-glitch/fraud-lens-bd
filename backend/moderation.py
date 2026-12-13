from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from evidence_models import Evidence
from database import get_db
from auth import get_current_user
from auth_models import User
from models import ScamReport, VerificationVote
from moderation_models import ModerationDecision
from schemas import (
    ModerationDecisionCreate,
    ModerationDecisionResponse,
    ReporterTrustResponse
)
from moderation_ai import (
    generate_ai_review,
    detect_suspicious_patterns
)

router = APIRouter(
    prefix="/moderation",
    tags=["Moderation"]
)


def require_moderator(
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "moderator":
        raise HTTPException(
            status_code=403,
            detail="Moderator access required."
        )

    return current_user

@router.post(
    "/reports/{report_id}/decision",
    response_model=ModerationDecisionResponse,
    status_code=201
)
def moderate_report(
    report_id: UUID,
    decision: ModerationDecisionCreate,
    db: Session = Depends(get_db),
    moderator: User = Depends(require_moderator)
):
    report = db.query(ScamReport).filter(
        ScamReport.id == report_id
    ).with_for_update().first()

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Report not found."
        )

    if report.user_id == moderator.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot moderate your own report."
        )

    if report.status != "Unverified":
        raise HTTPException(
            status_code=409,
            detail="Only unverified reports can be reviewed here."
        )

    reason = decision.reason.strip()

    if len(reason) < 10:
        raise HTTPException(
            status_code=422,
            detail="Please provide a meaningful reason."
        )


    if decision.new_status == "Verified":

        credible_votes = db.query(VerificationVote).filter(
            VerificationVote.report_id == report.id,
            VerificationVote.vote_type == "credible"
        ).count()

        suspicious_votes = db.query(VerificationVote).filter(
            VerificationVote.report_id == report.id,
            VerificationVote.vote_type == "suspicious"
        ).count()

        if not report.evidence_files:
            raise HTTPException(
                status_code=409,
                detail="Supporting evidence is required for verification."
            )

        if credible_votes < 2:
            raise HTTPException(
                status_code=409,
                detail="At least two credible community votes are required."
            )

        if credible_votes <= suspicious_votes:
            raise HTTPException(
                status_code=409,
                detail="Credible votes must exceed suspicious votes."
            )



    audit_record = ModerationDecision(
        report_id=report.id,
        moderator_id=moderator.id,
        previous_status=report.status,
        new_status=decision.new_status,
        reason=reason
    )

    report.status = decision.new_status

    try:
        db.add(audit_record)
        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(audit_record)

    return audit_record

def calculate_reporter_trust(
    user_id: UUID,
    db: Session
):
    reports = db.query(ScamReport).filter(
        ScamReport.user_id == user_id
    ).all()

    verified = sum(
        1 for report in reports
        if report.status == "Verified"
    )

    dismissed = sum(
        1 for report in reports
        if report.status == "Dismissed"
    )

    pending = sum(
        1 for report in reports
        if report.status in ("Unverified", "Disputed")
    )

    score = round(
        100 * (verified + 2) /
        (verified + dismissed + 4),
        2
    )

    return ReporterTrustResponse(
        trust_score=score,
        total_reports=len(reports),
        verified_reports=verified,
        dismissed_reports=dismissed,
        pending_reports=pending
    )


@router.get(
    "/trust/me",
    response_model=ReporterTrustResponse
)
def get_my_trust_score(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return calculate_reporter_trust(
        current_user.id,
        db
    )

@router.get("/reports")
def get_moderation_queue(
    db: Session = Depends(get_db),
    moderator: User = Depends(require_moderator)
):
    reports = (
        db.query(ScamReport)
        .filter(ScamReport.status == "Unverified")
        .order_by(ScamReport.created_at.asc())
        .all()
    )

    result = []

    for report in reports:
        credible = db.query(VerificationVote).filter(
            VerificationVote.report_id == report.id,
            VerificationVote.vote_type == "credible"
        ).count()

        suspicious = db.query(VerificationVote).filter(
            VerificationVote.report_id == report.id,
            VerificationVote.vote_type == "suspicious"
        ).count()

        result.append({
            "id": report.id,
            "scam_type": report.scam_type,
            "platform": report.platform,
            "description": report.description,
            "suspicious_identifier": report.suspicious_identifier,
            "amount_bdt": report.amount_bdt,
            "status": report.status,
            "created_at": report.created_at,
            "evidence_count": len(report.evidence_files or []),
            "credible_votes": credible,
            "suspicious_votes": suspicious,
            "reporter_trust": (
                calculate_reporter_trust(
                    report.user_id, db
                ).model_dump()
                if report.user_id else None
            ),
            "can_moderate": report.user_id != moderator.id
        })

    return {
        "total": len(result),
        "reports": result
    }
@router.get("/reports/{report_id}/evidence")
def inspect_report_evidence(
    report_id: UUID,
    db: Session = Depends(get_db),
    moderator: User = Depends(require_moderator)
):
    report = db.query(ScamReport).filter(
        ScamReport.id == report_id
    ).first()

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Report not found."
        )

    def get_evidence_details(filenames, owner_id):
        records = db.query(Evidence).filter(
            Evidence.filename.in_(filenames or []),
            Evidence.user_id == owner_id
        ).all()

        return [
            {
                "id": item.id,
                "original_name": item.original_name,
                "content_type": item.content_type,
                "file_size": item.file_size
            }
            for item in records
        ]

    votes = db.query(VerificationVote).filter(
        VerificationVote.report_id == report_id
    ).all()

    return {
        "report_id": report_id,
        "report_evidence": get_evidence_details(
            report.evidence_files,
            report.user_id
        ),
        "community_votes": [
            {
                "vote_id": vote.id,
                "vote_type": vote.vote_type,
                "created_at": vote.created_at,
                "evidence": get_evidence_details(
                    vote.evidence_files,
                    vote.user_id
                )
            }
            for vote in votes
        ]
    }


@router.get(
    "/reports/{report_id}/history",
    response_model=list[ModerationDecisionResponse]
)
def get_moderation_history(
    report_id: UUID,
    db: Session = Depends(get_db),
    moderator: User = Depends(require_moderator)
):
    report = db.query(ScamReport).filter(
        ScamReport.id == report_id
    ).first()

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Report not found."
        )

    return (
        db.query(ModerationDecision)
        .filter(ModerationDecision.report_id == report_id)
        .order_by(ModerationDecision.created_at.desc())
        .all()
    )


@router.post("/reports/{report_id}/ai-review")
def review_report_with_ai(
    report_id: UUID,
    db: Session = Depends(get_db),
    moderator: User = Depends(require_moderator)
):
    report = db.query(ScamReport).filter(
        ScamReport.id == report_id
    ).first()

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Report not found."
        )

    if report.user_id == moderator.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot review your own report."
        )

    credible = db.query(VerificationVote).filter(
        VerificationVote.report_id == report.id,
        VerificationVote.vote_type == "credible"
    ).count()

    suspicious = db.query(VerificationVote).filter(
        VerificationVote.report_id == report.id,
        VerificationVote.vote_type == "suspicious"
    ).count()

    patterns = detect_suspicious_patterns(report, db)

    ai_review = generate_ai_review(
        description=report.description,
        scam_type=report.scam_type,
        platform=report.platform,
        evidence_count=len(report.evidence_files or []),
        credible_votes=credible,
        suspicious_votes=suspicious
    )

    return {
        "report_id": str(report.id),
        "ai_review": ai_review,
        "pattern_detection": patterns,
        "disclaimer": (
            "AI findings are advisory only. "
            "The final decision belongs to a human moderator."
        )
    }
