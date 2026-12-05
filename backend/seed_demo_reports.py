"""Demo reports for the campaign graph and alerts (for local demos only).

Run from the backend folder:
    python seed_demo_reports.py            add the demo reports
    python seed_demo_reports.py --remove   delete them again

Every demo report starts with "[DEMO DATA]" in its description so it is
clearly marked as made-up data.
"""

import sys
from datetime import datetime, timedelta, timezone

from database import Base, SessionLocal, engine
from auth_models import User  # noqa: F401  (registers the users table)
from evidence_models import Evidence  # noqa: F401
from models import ScamReport, VerificationVote
from entity_models import ScamEntity, ReportEntity

PREFIX = "[DEMO DATA]"

SHOP = "Fake online shopping / E-commerce"
JOB = "Fake job / Recruitment offer"
PHISH = "Phishing / Suspicious links"

# (days_ago, scam_type, platform, identifier, description, amount)
DEMO_REPORTS = [
    # Campaign 1: fake gadget shop, linked through numbers, a website and a page name
    (0, SHOP, "Facebook", "01711112222",
     "Paid in advance for earbuds, never delivered.\nSeller / page: Trendy Gadgets BD", 3500),
    (1, SHOP, "Website", "trendy-gadgets.com",
     "Website took payment and nothing arrived.\nSeller payment number: 01711112222", 2800),
    (2, SHOP, "Facebook", "01711112222",
     "Received a cheap fake item instead of the branded one.", 4200),
    (3, SHOP, "Facebook", "Trendy Gadgets BD",
     "Page blocked me right after payment.\nSeller payment number: 01811113333", 1500),
    (4, SHOP, "bKash", "01811113333",
     "Seller asked for advance on bKash and then stopped replying.", 2000),
    # Campaign 2: fake job page
    (1, JOB, "Facebook", "Quick Jobs Dhaka",
     "Page asked for a registration fee before an interview.", 1000),
    (3, JOB, "Facebook", "Quick Jobs Dhaka",
     "Paid the fee, then the page stopped answering messages.", 1000),
    (5, JOB, "SMS / Phone call", "01922223333",
     "Caller offered a job and asked for a fee.\nSeller / page: Quick Jobs Dhaka", 1200),
    # A single report (does not form a campaign)
    (2, PHISH, "SMS / Phone call", "fake-lottery-bd.example",
     "SMS with a link claiming I won a lottery prize.", None),
]


def seed(db):
    existing = (
        db.query(ScamReport)
        .filter(ScamReport.description.like(f"{PREFIX}%"))
        .count()
    )
    if existing:
        print(f"Demo reports already exist ({existing}). Nothing added.")
        return

    now = datetime.now(timezone.utc)
    for days_ago, scam_type, platform, identifier, text, amount in DEMO_REPORTS:
        db.add(
            ScamReport(
                scam_type=scam_type,
                platform=platform,
                suspicious_identifier=identifier,
                description=f"{PREFIX} {text}",
                amount_bdt=amount,
                evidence_files=[],
                status="Unverified",
                created_at=now - timedelta(days=days_ago),
            )
        )

    db.commit()
    print(f"Added {len(DEMO_REPORTS)} demo reports.")


def remove(db):
    ids = [
        row[0]
        for row in db.query(ScamReport.id)
        .filter(ScamReport.description.like(f"{PREFIX}%"))
        .all()
    ]

    if not ids:
        print("No demo reports found.")
        return

    db.query(VerificationVote).filter(
        VerificationVote.report_id.in_(ids)
    ).delete(synchronize_session=False)
    db.query(ReportEntity).filter(
        ReportEntity.report_id.in_(ids)
    ).delete(synchronize_session=False)
    db.query(ScamReport).filter(ScamReport.id.in_(ids)).delete(
        synchronize_session=False
    )
    db.flush()

    # Remove entities that no longer belong to any report
    still_linked = {
        row[0] for row in db.query(ReportEntity.entity_id).distinct().all()
    }
    for entity in db.query(ScamEntity).all():
        if entity.id not in still_linked:
            db.delete(entity)

    db.commit()
    print(f"Removed {len(ids)} demo reports.")


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        if "--remove" in sys.argv:
            remove(session)
        else:
            seed(session)
    finally:
        session.close()