"""Fixtures da integração com o Drive: sessão sob RLS e profissionais fictícios."""

import uuid
from collections.abc import Callable

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import Settings


@pytest.fixture
def sessao_http(sessao_da_aplicacao: Session) -> Session:
    """Sessão usada pela aplicação nos testes HTTP: papel saudia_app, sob RLS."""
    return sessao_da_aplicacao


@pytest.fixture
def criar_dono(sessao_da_aplicacao: Session) -> Callable[[], uuid.UUID]:
    """Fábrica de profissionais fictícios inseridos direto na tabela."""

    def criar() -> uuid.UUID:
        usuario = uuid.uuid4()
        sessao_da_aplicacao.execute(
            text(
                "INSERT INTO users (id, email, name, password_hash, role, status,"
                " must_change_password, totp_enabled, failed_attempts) VALUES (:id, :email,"
                " 'Fictício', 'hash', 'profissional', 'active', false, false, 0)"
            ),
            {"id": usuario, "email": f"{usuario.hex[:10]}@exemplo.test"},
        )
        return usuario

    return criar


@pytest.fixture
def settings_drive() -> Settings:
    """Configurações de teste com o app OAuth do Google fictício configurado."""
    return Settings(
        database_url="postgresql+psycopg://ficticio",
        jwt_secret="segredo-jwt-ficticio-apenas-para-testes",
        encryption_key=Fernet.generate_key().decode(),
        google_client_id="id-ficticio",
        google_client_secret="segredo-google-ficticio",
        google_redirect_uri="http://localhost:8000/api/v1/integrations/google-drive/callback",
        frontend_url="http://frontend.test",
    )


@pytest.fixture
def settings(settings_drive: Settings) -> Settings:
    """Nos testes do Drive a aplicação já nasce com o app OAuth do Google configurado."""
    return settings_drive
