"""Índice de arquivos do Drive e sua ligação com os pacientes do dono.

A associação automática é determinística: o nome do arquivo precisa casar com exatamente um
paciente ativo do dono (via `PatientService`). Sem isso o arquivo fica "não identificado".
Nunca há correspondência aproximada nem IA. A decisão manual do profissional prevalece.
"""

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.modules.integrations.models import DriveFile
from app.modules.integrations.models.drive_file import (
    AMBIGUOUS,
    AUTO,
    INVALID_NAME,
    MANUAL,
    PATIENT_NOT_FOUND,
    UNLINKED,
)
from app.modules.integrations.repositories.drive_file_repository import DriveFileRepository
from app.modules.integrations.services.file_names import parse_file_name
from app.modules.integrations.services.google_drive_client import DrivePdf
from app.modules.patients.services.patient_service import (
    PatientIdentity,
    PatientService,
    normalize_identification_number,
    normalize_name,
)


class DriveFileNotFoundError(Exception):
    """Arquivo inexistente ou de outro profissional (indistinguíveis de propósito)."""


@dataclass(frozen=True)
class ListingSummary:
    """Resultado de aplicar uma listagem do Drive ao índice."""

    added: int
    removed: int
    identified: int
    unidentified: int


@dataclass(frozen=True)
class PatientFile:
    """Arquivo indexado já confirmado como do paciente, na visão de outros módulos."""

    id: uuid.UUID
    name: str
    size_bytes: int | None


def reason_for(file: DriveFile) -> str | None:
    """Retorna o motivo de um arquivo não identificado; None se ele tem paciente.

    Paciente excluído (a FK zera `patient_id`) sem motivo gravado vira `patient_not_found`.
    """
    if file.patient_id is not None:
        return None
    return file.unidentified_reason or PATIENT_NOT_FOUND


class DriveFileService:
    """Casos de uso dos arquivos indexados de um profissional."""

    def __init__(self, session: Session, owner_id: uuid.UUID, patients: PatientService) -> None:
        self._session = session
        self._owner_id = owner_id
        self._patients = patients
        self._files = DriveFileRepository(session)

    # region Sincronização

    def apply_listing(self, pdfs: Sequence[DrivePdf]) -> ListingSummary:
        """Torna o índice igual à listagem: acrescenta, atualiza e remove, e associa.

        Não faz commit (roda dentro da tarefa de sincronização, que confirma ao final).
        """
        existing = self._files.by_drive_id(self._owner_id)
        patients = self._patients.active_by_name()  # uma consulta para a listagem inteira
        added = 0
        for pdf in pdfs:
            file = existing.get(pdf.id)
            if file is None:
                file = DriveFile(owner_id=self._owner_id, drive_file_id=pdf.id, name=pdf.name)
                added += 1
            file.name, file.size_bytes, file.modified_at = pdf.name, pdf.size_bytes, pdf.modified_at
            if file.association_source != MANUAL:
                self._associate_automatically(file, patients)
            self._files.add(file)
        removed = self._files.delete_missing(self._owner_id, keep={p.id for p in pdfs})
        identified, unidentified = self._files.count_by_situation(self._owner_id)
        return ListingSummary(added, removed, identified, unidentified)

    def _associate_automatically(
        self, file: DriveFile, patients: Mapping[str, Sequence[PatientIdentity]]
    ) -> None:
        """Aplica a regra de nomes; sem uma correspondência única o arquivo fica sem paciente.

        Casa o nome (sem diferenciar caixa) com os pacientes ativos e, se o arquivo traz número,
        exige o mesmo número de identificação. `patients` vem de `PatientService.active_by_name`.
        """
        parsed = parse_file_name(file.name)
        if parsed is None:
            self._set(file, None, INVALID_NAME)
            return
        found = patients.get(normalize_name(parsed.patient_name).lower(), [])
        number = normalize_identification_number(parsed.identification_number)
        if number is not None:
            found = [p for p in found if p.identification_number == number]
        if len(found) == 1:
            self._set(file, found[0].id, None)
        else:
            self._set(file, None, AMBIGUOUS if found else PATIENT_NOT_FOUND)

    @staticmethod
    def _set(file: DriveFile, patient_id: uuid.UUID | None, reason: str | None) -> None:
        file.patient_id = patient_id
        file.unidentified_reason = reason
        file.association_source = AUTO if patient_id is not None else None

    # endregion

    # region Consulta e associação manual

    def list_files(
        self, *, identified: bool | None, patient_id: uuid.UUID | None, limit: int, offset: int
    ) -> Sequence[DriveFile]:
        """Lista os arquivos do dono, com filtro de situação e de paciente."""
        return self._files.list_by_owner(
            self._owner_id,
            identified=identified,
            patient_id=patient_id,
            limit=limit,
            offset=offset,
        )

    def files_of_patient(
        self, patient_id: uuid.UUID, file_ids: Sequence[uuid.UUID]
    ) -> list[PatientFile]:
        """Retorna id, nome e tamanho dos arquivos pedidos, na ordem pedida.

        Todos precisam ser do dono e estar associados a este paciente. Levanta
        DriveFileNotFoundError para qualquer um que não atenda, sem distinguir o motivo.
        """
        files = [self._get(file_id) for file_id in dict.fromkeys(file_ids)]
        if any(file.patient_id != patient_id for file in files):
            raise DriveFileNotFoundError
        return [PatientFile(file.id, file.name, file.size_bytes) for file in files]

    def associate(self, file_id: uuid.UUID, patient_id: uuid.UUID) -> DriveFile:
        """Liga o arquivo a um paciente do dono (decisão manual). Retorna o arquivo.

        Levanta DriveFileNotFoundError ou PatientNotFoundError (igual para outro dono).
        """
        file = self._get(file_id)
        patient = self._patients.get(patient_id)
        file.patient_id = patient.id
        file.unidentified_reason = None
        file.association_source = MANUAL
        self._commit(file)
        return file

    def unassociate(self, file_id: uuid.UUID) -> DriveFile:
        """Desfaz a associação; a regra automática não a refaz depois. Levanta se não existir."""
        file = self._get(file_id)
        file.patient_id = None
        file.unidentified_reason = UNLINKED
        file.association_source = MANUAL
        self._commit(file)
        return file

    # endregion

    def _get(self, file_id: uuid.UUID) -> DriveFile:
        file = self._files.get(self._owner_id, file_id)
        if file is None:
            raise DriveFileNotFoundError
        return file

    def _commit(self, file: DriveFile) -> None:
        self._files.save(file)
        self._session.commit()
