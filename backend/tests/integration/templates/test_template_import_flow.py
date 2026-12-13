"""Fluxo completo: envio pela API, worker real processando a fila e revisão do profissional."""

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.database import create_session_factory
from app.modules.identity.models import User
from app.modules.templates.schemas.structure import TemplateStructure
from app.modules.templates.services.import_job import register
from app.shared.jobs.handlers import build_registry
from app.shared.jobs.runner import JobRunner
from tests.support.clock import RelogioFalso
from tests.support.pdfs import gerar_pdf

URL = "/api/v1/templates"
ESTRUTURA = {
    "schema_version": 1,
    "blocks": [{"type": "text", "id": "t", "text": "{{campo}}"}],
    "fields": [{"id": "campo", "label": "Campo", "kind": "variable", "instruction": "Preencher"}],
}
NORMALIZADA = TemplateStructure.model_validate(ESTRUTURA).model_dump(mode="json")


def _runner(
    sessao: Session, settings: Settings, relogio: RelogioFalso, resposta: Callable[..., Any]
) -> JobRunner:
    """Worker de teste: mesma conexão (transação desfeita no fim) e IA simulada por HTTP."""
    fabrica: sessionmaker[Session] = create_session_factory(
        sessao.get_bind(), join_transaction_mode="create_savepoint"
    )
    registro = build_registry()
    cliente = httpx.Client(transport=httpx.MockTransport(resposta))
    register(registro, settings.encryption_key, allow_fake=False, http_client=cliente)
    return JobRunner(fabrica, registro, clock=relogio, backoff_seconds=30)


@pytest.fixture
def profissional(
    client: TestClient,
    criar_usuario: Callable[..., User],
    autenticar: Callable[[User], dict[str, str]],
) -> dict[str, str]:
    cabecalho = autenticar(criar_usuario())
    credencial = {
        "provider": "openai_compatible",
        "model": "m",
        "api_key": "chave-ficticia",
        "base_url": "http://localhost:11434/v1",
    }
    client.put("/api/v1/ai-credential", json=credencial, headers=cabecalho)
    return cabecalho


def _enviar(client: TestClient, cabecalho: dict[str, str]) -> str:
    arquivo = {"file": ("m.pdf", gerar_pdf(), "application/pdf")}
    resposta = client.post(
        URL, data={"name": "Avaliação", "declaration": "true"}, files=arquivo, headers=cabecalho
    )
    return str(resposta.json()["template_id"])


def test_deveria_importar_revisar_e_confirmar_o_modelo_do_envio_ate_a_confirmacao(
    client: TestClient,
    profissional: dict[str, str],
    sessao_http: Session,
    settings: Settings,
    relogio: RelogioFalso,
) -> None:
    # Arrange
    def ia(_: httpx.Request) -> httpx.Response:
        texto = json.dumps(ESTRUTURA)
        return httpx.Response(200, json={"choices": [{"message": {"content": texto}}]})

    modelo = _enviar(client, profissional)
    antes = client.get(f"{URL}/{modelo}", headers=profissional).json()

    # Act
    processou = _runner(sessao_http, settings, relogio, ia).run_once()
    depois = client.get(f"{URL}/{modelo}", headers=profissional).json()
    confirmado = client.post(f"{URL}/{modelo}/confirm", headers=profissional).json()

    # Assert
    assert antes["status"] == "importing" and processou is True
    assert depois["status"] == "review" and depois["content"] == NORMALIZADA
    assert confirmado["status"] == "confirmed"


def test_deveria_registrar_a_falha_no_modelo_quando_a_ia_recusa_a_chave(
    client: TestClient,
    profissional: dict[str, str],
    sessao_http: Session,
    settings: Settings,
    relogio: RelogioFalso,
) -> None:
    # Arrange
    modelo = _enviar(client, profissional)

    # Act
    _runner(sessao_http, settings, relogio, lambda _: httpx.Response(401, json={})).run_once()

    # Assert
    detalhe = client.get(f"{URL}/{modelo}", headers=profissional).json()
    estado_da_tarefa: str = sessao_http.execute(text("SELECT status FROM jobs")).scalar_one()
    assert (detalhe["status"], detalhe["error_code"]) == ("failed", "ai_invalid_key")
    assert estado_da_tarefa == "succeeded"  # a tarefa conclui; a falha fica no modelo


def test_deveria_repetir_apos_erro_temporario_e_concluir_na_segunda_tentativa(
    client: TestClient,
    profissional: dict[str, str],
    sessao_http: Session,
    settings: Settings,
    relogio: RelogioFalso,
) -> None:
    # Arrange
    chamadas = {"n": 0}

    def ia(_: httpx.Request) -> httpx.Response:
        chamadas["n"] += 1
        if chamadas["n"] == 1:
            return httpx.Response(429, json={})
        texto = json.dumps(ESTRUTURA)
        return httpx.Response(200, json={"choices": [{"message": {"content": texto}}]})

    modelo = _enviar(client, profissional)
    runner = _runner(sessao_http, settings, relogio, ia)

    # Act
    runner.run_once()
    meio = client.get(f"{URL}/{modelo}", headers=profissional).json()["status"]
    relogio.avancar(seconds=30)
    runner.run_once()

    # Assert
    assert meio == "importing"
    assert client.get(f"{URL}/{modelo}", headers=profissional).json()["status"] == "review"
