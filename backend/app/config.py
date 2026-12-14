"""Configuração da aplicação, lida somente de variáveis de ambiente."""

from pydantic import ValidationError
from pydantic_settings import BaseSettings

SEGREDO_MINIMO_EM_PRODUCAO = 32
MARCADOR_DE_VALOR_DE_EXEMPLO = "change-me"


class ConfigurationError(RuntimeError):
    """Configuração inválida ou ausente. A mensagem cita só nomes de variáveis, nunca valores."""


class Settings(BaseSettings):
    """Variáveis de ambiente da aplicação."""

    database_url: str
    jwt_secret: str
    encryption_key: str
    environment: str = "development"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    challenge_token_minutes: int = 5
    max_failed_attempts: int = 5
    lockout_minutes: int = 15
    job_poll_seconds: float = 2.0
    job_lock_seconds: int = 300
    job_backoff_seconds: int = 30
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str | None = None
    frontend_url: str = "http://localhost:5173"

    @property
    def is_production(self) -> bool:
        """Indica se a aplicação roda em produção (cookies Secure e segredos fortes)."""
        return self.environment == "production"

    @property
    def google_drive_configured(self) -> bool:
        """Indica se as três variáveis do app OAuth do Google estão definidas."""
        return bool(
            self.google_client_id and self.google_client_secret and self.google_redirect_uri
        )

    def weak_secrets(self) -> list[str]:
        """Lista os nomes dos segredos fracos: curtos demais ou com valor de exemplo."""
        segredos = {"JWT_SECRET": self.jwt_secret, "ENCRYPTION_KEY": self.encryption_key}
        return [
            nome
            for nome, valor in segredos.items()
            if len(valor) < SEGREDO_MINIMO_EM_PRODUCAO or MARCADOR_DE_VALOR_DE_EXEMPLO in valor
        ]


class DatabaseSettings(BaseSettings):
    """Somente a URL do banco, para comandos que não precisam dos demais segredos (migrações)."""

    database_url: str


def load_database_url() -> str:
    """Carrega apenas DATABASE_URL do ambiente; levanta ConfigurationError se faltar."""
    try:
        return DatabaseSettings().database_url  # type: ignore[call-arg]
    except ValidationError:
        raise ConfigurationError("Configuração inválida ou ausente: DATABASE_URL") from None


def load_settings() -> Settings:
    """Carrega e valida as configurações; levanta ConfigurationError citando as variáveis."""
    try:
        settings = Settings()  # type: ignore[call-arg]  # valores vêm do ambiente
    except ValidationError as erro:
        variaveis = sorted({str(e["loc"][0]).upper() for e in erro.errors()})
        raise ConfigurationError(
            f"Configuração inválida ou ausente: {', '.join(variaveis)}"
        ) from None
    if settings.is_production and (fracos := settings.weak_secrets()):
        raise ConfigurationError(f"Segredo fraco ou de exemplo em produção: {', '.join(fracos)}")
    return settings
