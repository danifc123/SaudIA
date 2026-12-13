import pytest

from app.config import ConfigurationError, load_settings

URL_FICTICIA = "postgresql+psycopg://usuario_ficticio:senha_ficticia@localhost:5432/banco_ficticio"


def test_deveria_falhar_na_inicializacao_quando_database_url_estiver_ausente(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("POSTGRES_PASSWORD", "valor-que-nao-pode-vazar")

    # Act
    with pytest.raises(ConfigurationError) as erro:
        load_settings()

    # Assert
    assert "DATABASE_URL" in str(erro.value)
    assert "valor-que-nao-pode-vazar" not in str(erro.value)


def test_deveria_carregar_configuracao_quando_variaveis_obrigatorias_estiverem_definidas(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    monkeypatch.setenv("DATABASE_URL", URL_FICTICIA)

    # Act
    settings = load_settings()

    # Assert
    assert settings.database_url == URL_FICTICIA
