"""Fixtures da credencial de IA: sessão sob RLS e um provedor HTTP simulado."""

from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.identity.routers.ai_credentials import get_ai_http_client


@pytest.fixture
def sessao_http(sessao_da_aplicacao: Session) -> Session:
    """Sessão usada pela aplicação nos testes HTTP: papel saudia_app, sob RLS."""
    return sessao_da_aplicacao


@pytest.fixture
def provedor_simulado(client: TestClient) -> Iterator[dict[str, int]]:
    """Troca o cliente HTTP da IA por um simulado; `status` define a resposta do provedor."""
    estado = {"status": 200, "chamadas": 0}

    def handler(_: httpx.Request) -> httpx.Response:
        estado["chamadas"] += 1
        if estado["status"] != 200:
            return httpx.Response(estado["status"], json={"erro": "x"})
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    cliente = httpx.Client(transport=httpx.MockTransport(handler))
    client.app.dependency_overrides[get_ai_http_client] = lambda: cliente  # type: ignore[attr-defined]
    yield estado
