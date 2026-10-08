from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, new_uuid


class Patient(Base):
    """Clinical Core patients table (OCULAR PostgreSQL; 0007 creates it if absent).

    The Gateway role may read only id, organization_id, medical_record_number, dob,
    sex and name (0007 + 0008): query those columns explicitly (PatientRepository),
    never the whole entity. `status` is mapped only so dev tooling and tests can
    insert rows — it is not readable by the Gateway role.
    """

    __tablename__ = "patients"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(Text)
    medical_record_number: Mapped[str | None] = mapped_column(Text)
    dob: Mapped[date | None] = mapped_column(Date)
    sex: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
