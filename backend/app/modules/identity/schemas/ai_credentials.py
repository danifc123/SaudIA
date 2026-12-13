"""Schemas da credencial de IA. A chave só entra; nunca sai."""

from datetime import datetime

from pydantic import BaseModel, Field


class AICredentialRequest(BaseModel):
    """Cadastro ou troca da credencial."""

    provider: str = Field(min_length=1, max_length=30)
    model: str = Field(min_length=1, max_length=100)
    api_key: str = Field(min_length=1, max_length=500, repr=False)
    base_url: str | None = Field(default=None, max_length=300)


class AICredentialPublic(BaseModel):
    """Credencial devolvida ao cliente: sem a chave, só o final mascarado."""

    provider: str
    model: str
    base_url: str | None
    masked_key: str
    updated_at: datetime


class AICredentialTestResponse(BaseModel):
    """Resultado do teste de conexão."""

    ok: bool
    error: str | None = None
