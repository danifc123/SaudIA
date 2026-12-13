import pytest

from app.config import ConfigurationError, load_database_url

URL_FICTICIA = "postgresql+psycopg://usuario_ficticio:senha_ficticia@localhost:5432/banco_ficticio"


def test_deveria_carregar_somente_a_database_url_sem_exigir_os_demais_segredos(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    monkeypatch.setenv("DATABASE_URL", URL_FICTICIA)
    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.delenv("ENCRYPTION_KEY", raising=False)

    # Act
    url = load_database_url()

    # Assert
    assert url == URL_FICTICIA


def test_deveria_falhar_citando_database_url_quando_ela_estiver_ausente(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    monkeypatch.delenv("DATABASE_URL", raising=False)

    # Act
    with pytest.raises(ConfigurationError) as erro:
        load_database_url()

    # Assert
    assert "DATABASE_URL" in str(erro.value)
