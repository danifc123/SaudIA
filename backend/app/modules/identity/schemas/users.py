"""Contratos HTTP de gestão de contas."""

import uuid

from pydantic import BaseModel, ConfigDict, Field

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class CreateUserRequest(BaseModel):
    """Dados para criar um profissional. O papel é sempre profissional."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(pattern=EMAIL_PATTERN, max_length=320)
    name: str = Field(min_length=1, max_length=200)
    temporary_password: str


class TemporaryPasswordRequest(BaseModel):
    """Nova senha temporária definida pelo admin."""

    model_config = ConfigDict(extra="forbid")

    temporary_password: str


class ChangeOwnPasswordRequest(BaseModel):
    """Troca da própria senha."""

    model_config = ConfigDict(extra="forbid")

    current_password: str
    new_password: str


class UserResponse(BaseModel):
    """Dados cadastrais e de status. Nunca inclui hash, segredo 2FA ou tokens."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    name: str
    role: str
    status: str
    totp_enabled: bool
