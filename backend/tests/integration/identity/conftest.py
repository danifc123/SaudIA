"""Fixtures de identidade: as rotas usam a sessão comum de teste (superusuário, sem RLS)."""

import pytest
from sqlalchemy.orm import Session


@pytest.fixture
def sessao_http(session: Session) -> Session:
    """Sessão usada pela aplicação nos testes HTTP de identidade."""
    return session
