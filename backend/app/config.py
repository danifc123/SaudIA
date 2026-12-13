"""Configuração da aplicação, lida somente de variáveis de ambiente."""

from pydantic import ValidationError
from pydantic_settings import BaseSettings


class ConfigurationError(RuntimeError):
    """Configuração inválida ou ausente. A mensagem cita só nomes de variáveis, nunca valores."""


class Settings(BaseSettings):
    """Variáveis de ambiente da aplicação."""

    database_url: str


def load_settings() -> Settings:
    """Carrega e valida as configurações; levanta ConfigurationError citando as variáveis."""
    try:
        return Settings()  # type: ignore[call-arg]  # valores vêm do ambiente
    except ValidationError as erro:
        variaveis = sorted({str(e["loc"][0]).upper() for e in erro.errors()})
        raise ConfigurationError(
            f"Configuração inválida ou ausente: {', '.join(variaveis)}"
        ) from None
