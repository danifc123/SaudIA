"""Fixtures de pacientes: profissionais fictícios para os testes de repositório e API."""

import uuid
from collections.abc import Callable

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session


@pytest.fixture
def criar_dono() -> Callable[[Session], uuid.UUID]:
    """Fábrica de donos: usuários fictícios inseridos direto na tabela (sem usar o identity)."""

    def criar(sessao: Session) -> uuid.UUID:
        usuario = uuid.uuid4()
        sessao.execute(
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
def sessao_http(sessao_da_aplicacao: Session) -> Session:
    """Sessão usada pela aplicação nos testes HTTP de pacientes: papel saudia_app, sob RLS."""
    return sessao_da_aplicacao
