"""Modelo do paciente: cadastro mínimo, sempre pertencente a um único profissional."""

import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Patient(Base):
    """Paciente de um profissional. A RLS do banco restringe as linhas ao `owner_id`."""

    __tablename__ = "patients"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(200))
    identification_number: Mapped[str | None] = mapped_column(String(20), default=None)
    birth_date: Mapped[date | None] = mapped_column(Date, default=None)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


# Homônimos: mesmo dono, nome (sem caixa) e número; a ausência de número conta como valor
Index(
    "uq_patients_owner_name_identification",
    Patient.owner_id,
    func.lower(Patient.name),
    func.coalesce(Patient.identification_number, ""),
    unique=True,
)
