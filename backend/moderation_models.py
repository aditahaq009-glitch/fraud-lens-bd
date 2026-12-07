import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID

from database import Base


class ModerationDecision(Base):
    __tablename__ = "moderation_decisions"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    report_id = Column(
        UUID(as_uuid=True),
        ForeignKey("scam_reports.id"),
        nullable=False,
        index=True
    )

    moderator_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )

    previous_status = Column(String(30), nullable=False)

    new_status = Column(String(30), nullable=False)

    reason = Column(Text, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
