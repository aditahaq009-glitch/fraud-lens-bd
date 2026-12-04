import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column, String, DateTime, ForeignKey, UniqueConstraint
)
from sqlalchemy.dialects.postgresql import UUID

from database import Base


class ScamEntity(Base):
    """A searchable thing found in reports: a phone/wallet number,
    a domain, or a seller/page name."""

    __tablename__ = "scam_entities"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    entity_type = Column(String(20), nullable=False)  # number | domain | name
    entity_value = Column(String(255), nullable=False)
    normalized_value = Column(String(255), nullable=False, index=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "entity_type",
            "normalized_value",
            name="unique_entity_type_value"
        ),
    )


class ReportEntity(Base):
    """Links one report to the entities mentioned in it."""

    __tablename__ = "report_entities"

    report_id = Column(
        UUID(as_uuid=True),
        ForeignKey("scam_reports.id"),
        primary_key=True
    )

    entity_id = Column(
        UUID(as_uuid=True),
        ForeignKey("scam_entities.id"),
        primary_key=True
    )