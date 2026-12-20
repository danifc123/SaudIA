"""Regras de negócio de pacientes. Sempre age em nome de um único profissional (o dono)."""

import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.modules.patients.models import Patient
from app.modules.patients.repositories.patient_repository import PatientRepository


@dataclass(frozen=True)
class PatientIdentity:
    """Identificação mínima de um paciente ativo, para quem precisa só casar nomes."""

    id: uuid.UUID
    identification_number: str | None


class PatientNotFoundError(Exception):
    """Paciente inexistente ou de outro profissional (indistinguíveis de propósito)."""


class InvalidPatientError(ValueError):
    """Dados do paciente fora das regras (nome em branco, data de nascimento futura)."""


class PatientNotArchivedError(Exception):
    """A exclusão definitiva só vale para paciente arquivado."""


def normalize_name(name: str) -> str:
    """Remove espaços das pontas e repetidos. Levanta InvalidPatientError se ficar vazio."""
    normalized = " ".join(name.split())
    if not normalized:
        raise InvalidPatientError("O nome do paciente é obrigatório")
    return normalized


def normalize_identification_number(number: str | None) -> str | None:
    """Remove espaços das pontas; vazio vira ausente. Retorna o número ou None."""
    cleaned = (number or "").strip()
    return cleaned or None


class PatientService:
    """Casos de uso de pacientes de um profissional."""

    def __init__(
        self,
        session: Session,
        owner_id: uuid.UUID,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        repository: PatientRepository | None = None,
    ) -> None:
        self._session = session
        self._owner_id = owner_id
        self._now = now
        self._patients = repository or PatientRepository(session)

    # region Consultas

    def get(self, patient_id: uuid.UUID) -> Patient:
        """Retorna o paciente do dono. Levanta PatientNotFoundError."""
        patient = self._patients.get(self._owner_id, patient_id)
        if patient is None:
            raise PatientNotFoundError
        return patient

    def list(
        self, *, query: str | None, include_archived: bool, limit: int, offset: int
    ) -> list[Patient]:
        """Lista os pacientes do dono por nome (ativos, ou também arquivados)."""
        return self._patients.list(
            self._owner_id,
            query=query,
            include_archived=include_archived,
            limit=limit,
            offset=offset,
        )

    def active_by_name(self) -> Mapping[str, Sequence[PatientIdentity]]:
        """Agrupa os pacientes ativos do dono pelo nome normalizado e em minúsculas.

        Uma única consulta; serve a quem precisa casar muitos nomes (ex.: arquivos do Drive).
        Homônimos ficam na mesma lista. Não há correspondência aproximada.
        """
        grouped: dict[str, list[PatientIdentity]] = {}
        for patient in self._patients.list_active(self._owner_id):
            key = normalize_name(patient.name).lower()
            grouped.setdefault(key, []).append(
                PatientIdentity(patient.id, patient.identification_number)
            )
        return grouped

    # endregion

    # region Escrita

    def create(
        self, name: str, identification_number: str | None, birth_date: date | None
    ) -> Patient:
        """Cadastra um paciente do dono. Levanta InvalidPatientError ou DuplicatePatientError."""
        self._validate_birth_date(birth_date)
        patient = self._patients.add(
            self._owner_id,
            name=normalize_name(name),
            identification_number=normalize_identification_number(identification_number),
            birth_date=birth_date,
        )
        self._session.commit()
        return patient

    def update(self, patient_id: uuid.UUID, changes: dict[str, Any]) -> Patient:
        """Altera só os campos informados (nome, número, nascimento). Retorna o paciente."""
        patient = self.get(patient_id)
        name = normalize_name(changes["name"]) if "name" in changes else patient.name
        number = (
            normalize_identification_number(changes["identification_number"])
            if "identification_number" in changes
            else patient.identification_number
        )
        birth_date = changes.get("birth_date", patient.birth_date)
        self._validate_birth_date(birth_date)
        self._patients.update(
            patient, name=name, identification_number=number, birth_date=birth_date
        )
        self._session.commit()
        return patient

    def archive(self, patient_id: uuid.UUID) -> Patient:
        """Arquiva o paciente (some das listagens padrão)."""
        patient = self.get(patient_id)
        patient.archived_at = self._now()
        self._patients.save(patient)
        self._session.commit()
        return patient

    def unarchive(self, patient_id: uuid.UUID) -> Patient:
        """Desarquiva o paciente."""
        patient = self.get(patient_id)
        patient.archived_at = None
        self._patients.save(patient)
        self._session.commit()
        return patient

    def delete(self, patient_id: uuid.UUID) -> None:
        """Exclui definitivamente um paciente arquivado. Levanta PatientNotArchivedError."""
        patient = self.get(patient_id)
        if patient.archived_at is None:
            raise PatientNotArchivedError
        self._patients.delete(patient)
        self._session.commit()

    # endregion

    def _validate_birth_date(self, birth_date: date | None) -> None:
        if birth_date is not None and birth_date > self._now().date():
            raise InvalidPatientError("A data de nascimento não pode estar no futuro")
