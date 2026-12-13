from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import Settings
from app.modules.identity.models import User, UserStatus
from app.modules.identity.services.authorization import get_current_user
from app.modules.identity.services.session_service import SessionService
from tests.support.clock import RelogioFalso


def _app_com_rota_protegida(client: TestClient) -> TestClient:
    app: FastAPI = client.app  # type: ignore[assignment]

    @app.get("/rota-protegida-de-teste")
    def protegida(usuario: Annotated[User, Depends(get_current_user)]) -> dict[str, str]:
        return {"id": str(usuario.id)}

    return client


def test_deveria_recusar_access_token_de_conta_suspensa_apos_a_emissao(
    client: TestClient,
    criar_usuario: Callable[..., User],
    session: Session,
    settings: Settings,
) -> None:
    # Arrange
    cliente = _app_com_rota_protegida(client)
    usuario = criar_usuario()
    emitida = SessionService(session, settings).issue_session(usuario)
    cabecalho = {"Authorization": f"Bearer {emitida.access_token}"}
    assert cliente.get("/rota-protegida-de-teste", headers=cabecalho).status_code == 200
    usuario.status = UserStatus.SUSPENDED.value
    session.flush()

    # Act
    resposta = cliente.get("/rota-protegida-de-teste", headers=cabecalho)

    # Assert
    assert resposta.status_code == 401


def test_deveria_recusar_requisicao_sem_token(client: TestClient) -> None:
    # Arrange
    cliente = _app_com_rota_protegida(client)

    # Act
    resposta = cliente.get("/rota-protegida-de-teste")

    # Assert
    assert resposta.status_code == 401


def test_deveria_recusar_access_token_expirado(
    client: TestClient,
    criar_usuario: Callable[..., User],
    session: Session,
    settings: Settings,
    relogio: RelogioFalso,
) -> None:
    # Arrange
    cliente = _app_com_rota_protegida(client)
    emitida = SessionService(session, settings, relogio).issue_session(criar_usuario())
    relogio.avancar(minutes=16)

    # Act
    resposta = cliente.get(
        "/rota-protegida-de-teste", headers={"Authorization": f"Bearer {emitida.access_token}"}
    )

    # Assert
    assert resposta.status_code == 401


def test_deveria_recusar_access_token_adulterado(
    client: TestClient,
    criar_usuario: Callable[..., User],
    session: Session,
    settings: Settings,
    relogio: RelogioFalso,
) -> None:
    # Arrange
    cliente = _app_com_rota_protegida(client)
    emitida = SessionService(session, settings, relogio).issue_session(criar_usuario())
    token = emitida.access_token
    adulterado = token[:-3] + ("AAA" if not token.endswith("AAA") else "BBB")

    # Act
    resposta = cliente.get(
        "/rota-protegida-de-teste", headers={"Authorization": f"Bearer {adulterado}"}
    )

    # Assert
    assert resposta.status_code == 401
