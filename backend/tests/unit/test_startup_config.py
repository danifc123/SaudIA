from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import ConfigurationError
from app.dependencies import get_settings
from app.main import create_app

FERNET_FICTICIA = "x" * 43 + "="


@pytest.fixture(autouse=True)
def _limpar_cache_de_configuracao() -> Iterator[None]:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _definir_ambiente(monkeypatch: pytest.MonkeyPatch, ambiente: str, jwt: str) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://ficticio")
    monkeypatch.setenv("ENVIRONMENT", ambiente)
    monkeypatch.setenv("JWT_SECRET", jwt)
    monkeypatch.setenv("ENCRYPTION_KEY", FERNET_FICTICIA)


def test_deveria_recusar_subir_em_producao_com_segredo_fraco(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    _definir_ambiente(monkeypatch, "production", "curto")

    # Act / Assert
    with pytest.raises(ConfigurationError) as erro, TestClient(create_app()):
        pass
    assert "JWT_SECRET" in str(erro.value)
    assert "curto" not in str(erro.value)


def test_deveria_subir_em_desenvolvimento_com_segredo_de_exemplo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    _definir_ambiente(monkeypatch, "development", "change-me-dev")

    # Act
    with TestClient(create_app()) as cliente:
        resposta = cliente.get("/health")

    # Assert
    assert resposta.status_code == 200
