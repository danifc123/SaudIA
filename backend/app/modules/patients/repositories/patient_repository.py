"""Acesso a dados de pacientes. Todo acesso é filtrado pelo dono (segunda camada, além da RLS)."""

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.patients.models import Patient


class DuplicatePatientError(Exception):
    """O profissional já tem um paciente com o mesmo nome e o mesmo número de identificação."""


def _escape_like(text: str) -> str:
    """Escapa os curingas do LIKE para a busca tratar `%` e `_` como texto comum."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class PatientRepository:
    """Persistência de pacientes, sempre restrita ao dono informado."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(
        self,
        owner_id: uuid.UUID,
        *,
        name: str,
        identification_number: str | None,
        birth_date: date | None,
    ) -> Patient:
        """Cria o paciente. Retorna o registro; levanta DuplicatePatientError se for homônimo."""
        patient = Patient(
            owner_id=owner_id,
            name=name,
            identification_number=identification_number,
            birth_date=birth_date,
        )
        self._persist(patient)
        return patient

    def get(self, owner_id: uuid.UUID, patient_id: uuid.UUID) -> Patient | None:
        """Busca um paciente do dono. Retorna o registro ou None (inclusive de outro dono)."""
        query = select(Patient).where(Patient.id == patient_id, Patient.owner_id == owner_id)
        return self._session.execute(query).scalar_one_or_none()

    def list_active(self, owner_id: uuid.UUID) -> list[Patient]:
        """Lista todos os pacientes ativos (não arquivados) do dono, em ordem estável."""
        statement = select(Patient).where(
            Patient.owner_id == owner_id, Patient.archived_at.is_(None)
        )
        return list(self._session.scalars(statement.order_by(Patient.id)))

    def list(
        self,
        owner_id: uuid.UUID,
        *,
        query: str | None,
        include_archived: bool,
        limit: int,
        offset: int,
    ) -> list[Patient]:
        """Lista os pacientes do dono por nome, com busca opcional. Retorna a página pedida."""
        statement = select(Patient).where(Patient.owner_id == owner_id)
        if not include_archived:
            statement = statement.where(Patient.archived_at.is_(None))
        if query:
            pattern = f"%{_escape_like(query)}%"
            statement = statement.where(Patient.name.ilike(pattern, escape="\\"))
        statement = statement.order_by(Patient.name, Patient.id).limit(limit).offset(offset)
        return list(self._session.scalars(statement))

    def update(
        self,
        patient: Patient,
        *,
        name: str,
        identification_number: str | None,
        birth_date: date | None,
    ) -> None:
        """Altera o cadastro. Levanta DuplicatePatientError se gerar homônimo (nada muda).

        As alterações acontecem dentro do savepoint: mudar o objeto antes dele faria o
        autoflush falhar fora da proteção e invalidaria a transação inteira.
        """
        try:
            with self._session.begin_nested():
                patient.name = name
                patient.identification_number = identification_number
                patient.birth_date = birth_date
        except IntegrityError as error:
            raise DuplicatePatientError from error

    def save(self, patient: Patient) -> None:
        """Grava alterações que não afetam a unicidade (ex.: arquivamento)."""
        self._session.flush()

    def delete(self, patient: Patient) -> None:
        """Remove definitivamente o paciente."""
        self._session.delete(patient)
        self._session.flush()

    def _persist(self, patient: Patient) -> None:
        """Grava em savepoint, para que um homônimo recusado não invalide a transação."""
        try:
            with self._session.begin_nested():
                self._session.add(patient)
        except IntegrityError as error:
            raise DuplicatePatientError from error
