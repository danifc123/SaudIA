"""Contratos HTTP da integração com o Google Drive. Nunca expõem token nem erro livre do Google."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

# Ids do Google Drive: letras, números, "_" e "-". Barrar o resto evita montar consultas e
# caminhos da API do Drive com texto livre do cliente.
DRIVE_ID_PATTERN = r"^[A-Za-z0-9_-]{1,100}$"
NOT_CONNECTED = "not_connected"  # estado informado quando o profissional não tem conexão


class AuthorizationResponse(BaseModel):
    """URL do Google para onde o navegador do profissional deve ir."""

    authorization_url: str


class ConnectionResponse(BaseModel):
    """Estado da conexão, da pasta e da última sincronização, com os totais do índice."""

    status: str
    folder_id: str | None
    folder_name: str | None
    last_sync_at: datetime | None
    last_sync_status: str | None
    last_error_code: str | None
    identified_files: int
    unidentified_files: int


class FolderResponse(BaseModel):
    """Pasta do Drive que o profissional pode escolher."""

    id: str
    name: str


class FolderChoiceRequest(BaseModel):
    """Pasta escolhida pelo profissional."""

    model_config = ConfigDict(extra="forbid")

    folder_id: str = Field(pattern=DRIVE_ID_PATTERN)


class SyncAccepted(BaseModel):
    """Resposta 202: a tarefa de sincronização enfileirada."""

    job_id: uuid.UUID


class PatientLinkRequest(BaseModel):
    """Paciente ao qual o arquivo será associado manualmente."""

    model_config = ConfigDict(extra="forbid")

    patient_id: uuid.UUID


class DriveFileResponse(BaseModel):
    """Arquivo do índice. `unidentified_reason` só aparece quando não há paciente."""

    id: uuid.UUID
    name: str
    size_bytes: int | None
    modified_at: datetime | None
    patient_id: uuid.UUID | None
    association_source: str | None
    unidentified_reason: str | None
