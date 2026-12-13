from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import Settings
from app.modules.identity.models import User
from app.modules.identity.services.session_service import SessionService

REFRESH = "/api/v1/auth/refresh"
LOGOUT = "/api/v1/auth/logout"


def _com_cookie(token: str) -> dict[str, str]:
    return {"Cookie": f"refresh_token={token}"}


def _token_do_cookie(resposta) -> str:  # type: ignore[no-untyped-def]
    return str(resposta.cookies["refresh_token"])


def test_deveria_trocar_o_refresh_token_a_cada_uso(
    client: TestClient,
    criar_usuario: Callable[..., User],
    session: Session,
    settings: Settings,
) -> None:
    # Arrange
    emitida = SessionService(session, settings).issue_session(criar_usuario())

    # Act
    resposta = client.post(REFRESH, headers=_com_cookie(emitida.refresh_token))

    # Assert
    assert resposta.status_code == 200
    assert resposta.json()["access_token"]
    assert _token_do_cookie(resposta) != emitida.refresh_token
    cookie = resposta.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert "path=/api/v1/auth" in cookie
    assert "secure" not in cookie


def test_deveria_revogar_a_sessao_quando_refresh_token_for_reutilizado(
    client: TestClient,
    criar_usuario: Callable[..., User],
    session: Session,
    settings: Settings,
) -> None:
    # Arrange
    emitida = SessionService(session, settings).issue_session(criar_usuario())
    primeira = client.post(REFRESH, headers=_com_cookie(emitida.refresh_token))
    novo = _token_do_cookie(primeira)

    # Act
    reuso = client.post(REFRESH, headers=_com_cookie(emitida.refresh_token))
    apos_reuso = client.post(REFRESH, headers=_com_cookie(novo))

    # Assert
    assert reuso.status_code == 401
    assert apos_reuso.status_code == 401


def test_deveria_recusar_refresh_sem_cookie(client: TestClient) -> None:
    # Arrange / Act
    resposta = client.post(REFRESH)

    # Assert
    assert resposta.status_code == 401


def test_deveria_marcar_o_cookie_como_secure_em_producao(
    client: TestClient,
    criar_usuario: Callable[..., User],
    session: Session,
    settings: Settings,
) -> None:
    # Arrange
    from app.dependencies import get_settings

    producao = settings.model_copy(update={"environment": "production"})
    client.app.dependency_overrides[get_settings] = lambda: producao  # type: ignore[attr-defined]
    emitida = SessionService(session, producao).issue_session(criar_usuario())

    # Act
    resposta = client.post(REFRESH, headers=_com_cookie(emitida.refresh_token))

    # Assert
    assert "secure" in resposta.headers["set-cookie"].lower()


def test_deveria_revogar_o_refresh_token_no_logout(
    client: TestClient,
    criar_usuario: Callable[..., User],
    session: Session,
    settings: Settings,
) -> None:
    # Arrange
    emitida = SessionService(session, settings).issue_session(criar_usuario())

    # Act
    saida = client.post(LOGOUT, headers=_com_cookie(emitida.refresh_token))
    depois = client.post(REFRESH, headers=_com_cookie(emitida.refresh_token))

    # Assert
    assert saida.status_code == 204
    assert depois.status_code == 401
