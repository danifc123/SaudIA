"""Cookie do refresh token."""

from fastapi import Response

from app.config import Settings

REFRESH_COOKIE_NAME = "refresh_token"
REFRESH_COOKIE_PATH = "/api/v1/auth"


def attach_refresh_cookie(response: Response, token: str, settings: Settings) -> None:
    """Grava o refresh token em cookie HttpOnly, SameSite=Strict, restrito à rota de auth.

    O flag Secure é ligado em produção.
    """
    response.set_cookie(
        REFRESH_COOKIE_NAME,
        token,
        max_age=settings.refresh_token_days * 24 * 3600,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        samesite="strict",
        secure=settings.is_production,
    )
