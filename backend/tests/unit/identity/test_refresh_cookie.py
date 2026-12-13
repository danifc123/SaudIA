from fastapi import Response

from app.config import Settings
from app.modules.identity.routers.cookies import REFRESH_COOKIE_NAME, attach_refresh_cookie


def _settings(ambiente: str) -> Settings:
    return Settings(
        database_url="postgresql+psycopg://ficticio",
        jwt_secret="x" * 40,
        encryption_key="y" * 44,
        environment=ambiente,
    )


def test_deveria_emitir_cookie_httponly_e_samesite_strict_restrito_a_rota_de_auth() -> None:
    # Arrange
    resposta = Response()

    # Act
    attach_refresh_cookie(resposta, "token-ficticio", _settings("development"))

    # Assert
    cookie = resposta.headers["set-cookie"].lower()
    assert cookie.startswith(f"{REFRESH_COOKIE_NAME}=token-ficticio")
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert "path=/api/v1/auth" in cookie
    assert "secure" not in cookie


def test_deveria_marcar_cookie_como_secure_em_producao() -> None:
    # Arrange
    resposta = Response()

    # Act
    attach_refresh_cookie(resposta, "token-ficticio", _settings("production"))

    # Assert
    assert "secure" in resposta.headers["set-cookie"].lower()
