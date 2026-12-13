from collections.abc import Callable
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.identity.models import User, UserStatus
from tests.support.clock import RelogioFalso

SENHA_PADRAO = "senha-ficticia-123"
LOGIN = "/api/v1/auth/login"


def _login(client: TestClient, email: str, senha: str):  # type: ignore[no-untyped-def]
    return client.post(LOGIN, json={"email": email, "password": senha})


def test_deveria_exigir_o_segundo_fator_sem_emitir_tokens_quando_credenciais_forem_validas(
    client: TestClient, criar_usuario: Callable[..., User]
) -> None:
    # Arrange
    usuario = criar_usuario()

    # Act
    resposta = _login(client, usuario.email, SENHA_PADRAO)

    # Assert
    corpo = resposta.json()
    assert resposta.status_code == 200
    assert corpo["status"] == "mfa_required"
    assert corpo["challenge_token"]
    assert "access_token" not in corpo
    assert "set-cookie" not in resposta.headers


def test_deveria_exigir_cadastro_do_2fa_quando_usuario_ainda_nao_ativou(
    client: TestClient, criar_usuario: Callable[..., User]
) -> None:
    # Arrange
    usuario = criar_usuario(totp_enabled=False)

    # Act
    resposta = _login(client, usuario.email, SENHA_PADRAO)

    # Assert
    assert resposta.json()["status"] == "mfa_enrollment_required"


def test_deveria_exigir_troca_de_senha_antes_do_2fa_quando_senha_for_provisoria(
    client: TestClient, criar_usuario: Callable[..., User], session: Session
) -> None:
    # Arrange
    usuario = criar_usuario(totp_enabled=False)
    usuario.must_change_password = True
    session.flush()

    # Act
    resposta = _login(client, usuario.email, SENHA_PADRAO)

    # Assert
    assert resposta.json()["status"] == "password_change_required"


def test_deveria_retornar_401_generico_quando_senha_estiver_incorreta(
    client: TestClient, criar_usuario: Callable[..., User]
) -> None:
    # Arrange
    usuario = criar_usuario()

    # Act
    resposta = _login(client, usuario.email, "senha-incorreta-123")

    # Assert
    assert resposta.status_code == 401
    assert resposta.json() == {"detail": "Credenciais inválidas"}


def test_deveria_retornar_401_identico_quando_email_nao_existir(
    client: TestClient, criar_usuario: Callable[..., User]
) -> None:
    # Arrange
    usuario = criar_usuario()
    senha_errada = _login(client, usuario.email, "senha-incorreta-123")

    # Act
    inexistente = _login(client, "ninguem@exemplo.test", "senha-incorreta-123")

    # Assert
    assert inexistente.status_code == senha_errada.status_code == 401
    assert inexistente.json() == senha_errada.json()


def test_deveria_retornar_401_identico_quando_conta_estiver_suspensa(
    client: TestClient, criar_usuario: Callable[..., User]
) -> None:
    # Arrange
    usuario = criar_usuario(status=UserStatus.SUSPENDED)

    # Act
    resposta = _login(client, usuario.email, SENHA_PADRAO)

    # Assert
    assert resposta.status_code == 401
    assert resposta.json() == {"detail": "Credenciais inválidas"}


def test_deveria_bloquear_a_conta_apos_cinco_falhas_consecutivas(
    client: TestClient,
    criar_usuario: Callable[..., User],
    session: Session,
    relogio: RelogioFalso,
) -> None:
    # Arrange
    usuario = criar_usuario()
    for _ in range(5):
        _login(client, usuario.email, "senha-incorreta-123")

    # Act
    com_senha_certa = _login(client, usuario.email, SENHA_PADRAO)

    # Assert
    session.refresh(usuario)
    assert com_senha_certa.status_code == 401
    assert com_senha_certa.json() == {"detail": "Credenciais inválidas"}
    assert usuario.locked_until is not None
    assert usuario.locked_until > relogio.agora + timedelta(minutes=14)


def test_deveria_zerar_o_contador_apos_login_bem_sucedido(
    client: TestClient, criar_usuario: Callable[..., User], session: Session
) -> None:
    # Arrange
    usuario = criar_usuario()
    for _ in range(4):
        _login(client, usuario.email, "senha-incorreta-123")

    # Act
    resposta = _login(client, usuario.email, SENHA_PADRAO)

    # Assert
    session.refresh(usuario)
    assert resposta.status_code == 200
    assert usuario.failed_attempts == 0
