import logging

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_deveria_responder_200_com_status_ok_quando_aplicacao_estiver_no_ar(
    client: TestClient,
) -> None:
    # Arrange: aplicação criada pela fixture

    # Act
    resposta = client.get("/health")

    # Assert
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "ok"


def test_deveria_retornar_apenas_status_no_corpo_do_health(client: TestClient) -> None:
    # Arrange: aplicação criada pela fixture

    # Act
    resposta = client.get("/health")

    # Assert
    assert resposta.json() == {"status": "ok"}


def test_deveria_registrar_somente_metadados_no_log_quando_requisicao_tiver_corpo(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    corpo_ficticio = "texto-ficticio-de-laudo-que-nao-pode-ir-para-o-log"
    caplog.set_level(logging.INFO, logger="saudia.access")

    # Act
    client.post("/health", content=corpo_ficticio)

    # Assert
    registros = " ".join(r.getMessage() for r in caplog.records)
    assert "POST" in registros
    assert "/health" in registros
    assert "405" in registros
    assert corpo_ficticio not in registros
