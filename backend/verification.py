
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import get_db
from models import ScamReport, VerificationVote
from evidence_models import Evidence
from auth_models import User
from auth import get_current_user
from schemas import VoteCreate, VoteResponse, VoteSummary
from fastapi.responses import FileResponse
import uploads

router = APIRouter(
    prefix="/reports",
    tags=["Community Verification"]
)


@router.post(
    "/{report_id}/vote",
    response_model=VoteResponse,
    status_code=201
)
def submit_vote(
    report_id: UUID,
    vote: VoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    report = db.query(ScamReport).filter(
        ScamReport.id == report_id
    ).first()

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Report not found."
        )

    if report.user_id == current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot vote on your own report."
        )

    existing_vote = db.query(VerificationVote).filter(
        VerificationVote.report_id == report_id,
        VerificationVote.user_id == current_user.id
    ).first()

    if existing_vote:
        raise HTTPException(
            status_code=409,
            detail="You have already voted on this report."
        )

    # Prevent duplicate evidence attachments
    if len(set(vote.evidence_files)) != len(vote.evidence_files):
        raise HTTPException(
            status_code=400,
            detail="Duplicate evidence files are not allowed."
        )

    # Validate supporting evidence ownership
    for filename in vote.evidence_files:
        evidence = db.query(Evidence).filter(
            Evidence.filename == filename,
            Evidence.user_id == current_user.id
        ).first()

        if not evidence:
            raise HTTPException(
                status_code=403,
                detail="Invalid evidence or evidence does not belong to you."
            )

        if not (uploads.UPLOAD_DIR / evidence.filename).is_file():
            raise HTTPException(
                status_code=404,
                detail="Supporting evidence file not found."
            )

    new_vote = VerificationVote(
        report_id=report_id,
        user_id=current_user.id,
        vote_type=vote.vote_type,
        evidence_files=vote.evidence_files
    )


    try:
        db.add(new_vote)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Vote could not be saved due to a conflict."
        )

    db.refresh(new_vote)

    return new_vote


@router.get(
    "/{report_id}/votes",
    response_model=VoteSummary
)
def get_vote_summary(
    report_id: UUID,
    db: Session = Depends(get_db)
):
    report = db.query(ScamReport).filter(
        ScamReport.id == report_id
    ).first()

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Report not found."
        )

    credible = db.query(VerificationVote).filter(
        VerificationVote.report_id == report_id,
        VerificationVote.vote_type == "credible"
    ).count()

    suspicious = db.query(VerificationVote).filter(
        VerificationVote.report_id == report_id,
        VerificationVote.vote_type == "suspicious"
    ).count()

    return VoteSummary(
        report_id=report_id,
        credible_votes=credible,
        suspicious_votes=suspicious,
        total_votes=credible + suspicious
    )
@router.get("/{report_id}/evidence")
def get_report_evidence(
    report_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    report = db.query(ScamReport).filter(
        ScamReport.id == report_id
    ).first()

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Report not found."
        )

    if (
        not report.share_evidence
        and report.user_id != current_user.id
        and current_user.role != "moderator"
    ):
        raise HTTPException(
            status_code=403,
            detail="This evidence is private."
        )

    evidence_records = db.query(Evidence).filter(
        Evidence.filename.in_(report.evidence_files or []),
        Evidence.user_id == report.user_id
    ).all()

    return {
        "report_id": report_id,
        "total": len(evidence_records),
        "evidence": [
            {
                "id": item.id,
                "content_type": item.content_type,
                "file_size": item.file_size
            }
            for item in evidence_records
        ]
    }
@router.get("/{report_id}/evidence/{evidence_id}")
def get_shared_evidence(
    report_id: UUID,
    evidence_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    report = db.query(ScamReport).filter(
        ScamReport.id == report_id
    ).first()

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Report not found."
        )

    if (
        not report.share_evidence
        and report.user_id != current_user.id
        and current_user.role != "moderator"
    ):
        raise HTTPException(
            status_code=403,
            detail="This evidence is private."
        )

    evidence = db.query(Evidence).filter(
        Evidence.id == evidence_id,
        Evidence.filename.in_(report.evidence_files or []),
        Evidence.user_id == report.user_id
    ).first()

    if not evidence:
        raise HTTPException(
            status_code=404,
            detail="Evidence not found for this report."
        )

    file_path = uploads.UPLOAD_DIR / evidence.filename

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Evidence file not found."
        )

    return FileResponse(
        path=file_path,
        media_type=evidence.content_type,
        filename=f"evidence-{evidence.id}{file_path.suffix}",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff"
        }
    )
