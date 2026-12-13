"""Contratos HTTP de pacientes. A entrada rejeita campos fora do cadastro mínimo."""

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

NAME_MAX_LENGTH = 200
IDENTIFICATION_MAX_LENGTH = 20


class PatientCreateRequest(BaseModel):
    """Dados para cadastrar um paciente."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=NAME_MAX_LENGTH)
    identification_number: str | None = Field(default=None, max_length=IDENTIFICATION_MAX_LENGTH)
    birth_date: date | None = None


class PatientUpdateRequest(BaseModel):
    """Alteração parcial: só os campos enviados mudam. O dono nunca é alterável."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=NAME_MAX_LENGTH)
    identification_number: str | None = Field(default=None, max_length=IDENTIFICATION_MAX_LENGTH)
    birth_date: date | None = None

    @field_validator("name")
    @classmethod
    def _name_cannot_be_null(cls, value: Any) -> Any:
        if value is None:
            raise ValueError("O nome do paciente não pode ser nulo")
        return value


class PatientResponse(BaseModel):
    """Dados do paciente. Nunca inclui o dono."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    identification_number: str | None
    birth_date: date | None
    archived_at: datetime | None
