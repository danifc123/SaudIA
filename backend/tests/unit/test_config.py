import pytest

from app.config import ConfigurationError, load_settings

URL_FICTICIA = "postgresql+psycopg://usuario_ficticio:senha_ficticia@localhost:5432/banco_ficticio"
JWT_FICTICIO = "segredo-jwt-ficticio-para-testes-com-mais-de-32-caracteres"
CHAVE_FICTICIA = "ZmFrZS1rZXktZm9yLXRlc3RzLW9ubHktMDEyMzQ1Njc4OTA="


@pytest.fixture
def ambiente_valido(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Define todas as variáveis obrigatórias com valores fictícios."""
    monkeypatch.setenv("DATABASE_URL", URL_FICTICIA)
    monkeypatch.setenv("JWT_SECRET", JWT_FICTICIO)
    monkeypatch.setenv("ENCRYPTION_KEY", CHAVE_FICTICIA)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    return monkeypatch


def test_deveria_falhar_na_inicializacao_quando_database_url_estiver_ausente(
    ambiente_valido: pytest.MonkeyPatch,
) -> None:
    # Arrange
    ambiente_valido.delenv("DATABASE_URL")
    ambiente_valido.setenv("POSTGRES_PASSWORD", "valor-que-nao-pode-vazar")

    # Act
    with pytest.raises(ConfigurationError) as erro:
        load_settings()

    # Assert
    assert "DATABASE_URL" in str(erro.value)
    assert "valor-que-nao-pode-vazar" not in str(erro.value)


def test_deveria_carregar_configuracao_quando_variaveis_obrigatorias_estiverem_definidas(
    ambiente_valido: pytest.MonkeyPatch,
) -> None:
    # Arrange: ambiente válido da fixture

    # Act
    settings = load_settings()

    # Assert
    assert settings.database_url == URL_FICTICIA
    assert settings.access_token_minutes == 15
    assert settings.environment == "development"


def test_deveria_falhar_na_inicializacao_quando_jwt_secret_estiver_ausente(
    ambiente_valido: pytest.MonkeyPatch,
) -> None:
    # Arrange
    ambiente_valido.delenv("JWT_SECRET")

    # Act
    with pytest.raises(ConfigurationError) as erro:
        load_settings()

    # Assert
    assert "JWT_SECRET" in str(erro.value)
    assert JWT_FICTICIO not in str(erro.value)


def test_deveria_recusar_segredo_de_exemplo_quando_ambiente_for_producao(
    ambiente_valido: pytest.MonkeyPatch,
) -> None:
    # Arrange
    ambiente_valido.setenv("ENVIRONMENT", "production")
    ambiente_valido.setenv("JWT_SECRET", "change-me-dev-only-jwt-secret-0000000000")

    # Act
    with pytest.raises(ConfigurationError) as erro:
        load_settings()

    # Assert
    assert "JWT_SECRET" in str(erro.value)
    assert "change-me" not in str(erro.value)


def test_deveria_recusar_segredo_curto_quando_ambiente_for_producao(
    ambiente_valido: pytest.MonkeyPatch,
) -> None:
    # Arrange
    ambiente_valido.setenv("ENVIRONMENT", "production")
    ambiente_valido.setenv("JWT_SECRET", "curto")

    # Act
    with pytest.raises(ConfigurationError) as erro:
        load_settings()

    # Assert
    assert "JWT_SECRET" in str(erro.value)


def test_deveria_aceitar_segredos_fortes_quando_ambiente_for_producao(
    ambiente_valido: pytest.MonkeyPatch,
) -> None:
    # Arrange
    ambiente_valido.setenv("ENVIRONMENT", "production")

    # Act
    settings = load_settings()

    # Assert
    assert settings.is_production is True


def test_deveria_usar_os_padroes_da_fila_quando_as_variaveis_nao_forem_definidas(
    ambiente_valido: pytest.MonkeyPatch,
) -> None:
    # Arrange: ambiente válido, sem variáveis da fila

    # Act
    settings = load_settings()

    # Assert
    assert (settings.job_poll_seconds, settings.job_lock_seconds, settings.job_backoff_seconds) == (
        2.0,
        300,
        30,
    )


def test_deveria_ler_da_configuracao_os_parametros_da_fila(
    ambiente_valido: pytest.MonkeyPatch,
) -> None:
    # Arrange
    ambiente_valido.setenv("JOB_POLL_SECONDS", "0.5")
    ambiente_valido.setenv("JOB_LOCK_SECONDS", "60")
    ambiente_valido.setenv("JOB_BACKOFF_SECONDS", "5")

    # Act
    settings = load_settings()

    # Assert
    assert (settings.job_poll_seconds, settings.job_lock_seconds, settings.job_backoff_seconds) == (
        0.5,
        60,
        5,
    )


def test_deveria_considerar_o_drive_nao_configurado_quando_faltar_qualquer_variavel_do_google(
    ambiente_valido: pytest.MonkeyPatch,
) -> None:
    # Arrange
    ambiente_valido.delenv("GOOGLE_CLIENT_ID", raising=False)
    ambiente_valido.setenv("GOOGLE_CLIENT_SECRET", "segredo-ficticio")
    ambiente_valido.setenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/callback")

    # Act
    settings = load_settings()

    # Assert
    assert settings.google_drive_configured is False


def test_deveria_considerar_o_drive_configurado_quando_as_tres_variaveis_do_google_existirem(
    ambiente_valido: pytest.MonkeyPatch,
) -> None:
    # Arrange
    ambiente_valido.setenv("GOOGLE_CLIENT_ID", "id-ficticio")
    ambiente_valido.setenv("GOOGLE_CLIENT_SECRET", "segredo-ficticio")
    ambiente_valido.setenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/callback")

    # Act
    settings = load_settings()

    # Assert
    assert settings.google_drive_configured is True
    assert settings.frontend_url.startswith("http")
