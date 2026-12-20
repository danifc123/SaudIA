"""Fixtures de laudos: sessão sob RLS (papel saudia_app) e profissionais fictícios."""

import uuid
from collections.abc import Callable

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import Settings
from tests.integration.reports.geracao import settings_de_teste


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
def settings() -> Settings:
    """Configurações de teste com a mesma chave de criptografia usada pelo cenário de laudos."""
    return settings_de_teste()
