from collections.abc import Callable, Sequence

import pyotp
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import Settings
from app.modules.identity.models import Role, User
from app.shared.crypto import decrypt
from tests.support.clock import RelogioFalso

SENHA = "senha-ficticia-123"
NOVA_SENHA = "nova-senha-ficticia-456"
LOGIN = "/api/v1/auth/login"
TROCA = "/api/v1/auth/password/change-required"
ENROLL = "/api/v1/auth/2fa/enroll"
CONFIRM = "/api/v1/auth/2fa/confirm"
LOGIN_2FA = "/api/v1/auth/login/2fa"


def _desafio(client: TestClient, usuario: User) -> dict[str, str]:
    resposta = client.post(LOGIN, json={"email": usuario.email, "password": SENHA})
    assert resposta.status_code == 200
    return resposta.json()  # type: ignore[no-any-return]


def _codigo(segredo: str, relogio: RelogioFalso) -> str:
    return pyotp.TOTP(segredo).at(relogio.agora)


def _sem_tokens(resposta) -> bool:  # type: ignore[no-untyped-def]
    return "access_token" not in resposta.json() and "set-cookie" not in resposta.headers


# region Troca de senha


def test_deveria_exigir_troca_de_senha_sem_emitir_tokens_no_primeiro_login(
    client: TestClient, criar_usuario: Callable[..., User], session: Session
) -> None:
    # Arrange
    usuario = criar_usuario(totp_enabled=False)
    usuario.must_change_password = True
    session.flush()
    desafio = _desafio(client, usuario)

    # Act
    resposta = client.post(
        TROCA, json={"challenge_token": desafio["challenge_token"], "new_password": NOVA_SENHA}
    )

    # Assert
    assert desafio["status"] == "password_change_required"
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "mfa_enrollment_required"
    assert _sem_tokens(resposta)
    session.refresh(usuario)
    assert usuario.must_change_password is False


def test_deveria_recusar_senha_nova_curta_na_troca_obrigatoria(
    client: TestClient, criar_usuario: Callable[..., User], session: Session
) -> None:
    # Arrange
    usuario = criar_usuario(totp_enabled=False)
    usuario.must_change_password = True
    session.flush()
    desafio = _desafio(client, usuario)

    # Act
    resposta = client.post(
        TROCA, json={"challenge_token": desafio["challenge_token"], "new_password": "curta"}
    )

    # Assert
    assert resposta.status_code == 422


# endregion

# region Cadastro do 2FA


def test_deveria_exigir_cadastro_do_2fa_quando_profissional_sem_2fa_fizer_login(
    client: TestClient, criar_usuario: Callable[..., User]
) -> None:
    # Arrange
    usuario = criar_usuario(role=Role.PROFISSIONAL, totp_enabled=False)

    # Act
    resposta = client.post(LOGIN, json={"email": usuario.email, "password": SENHA})

    # Assert
    assert resposta.json()["status"] == "mfa_enrollment_required"
    assert set(resposta.json()) == {"status", "challenge_token"}


def test_deveria_exigir_cadastro_do_2fa_quando_admin_sem_2fa_fizer_login(
    client: TestClient, criar_usuario: Callable[..., User]
) -> None:
    # Arrange
    usuario = criar_usuario(role=Role.ADMIN, totp_enabled=False)

    # Act
    resposta = client.post(LOGIN, json={"email": usuario.email, "password": SENHA})

    # Assert
    assert resposta.json()["status"] == "mfa_enrollment_required"
    assert set(resposta.json()) == {"status", "challenge_token"}


def _iniciar_cadastro(client: TestClient, usuario: User) -> tuple[str, str]:
    desafio = _desafio(client, usuario)
    resposta = client.post(ENROLL, json={"challenge_token": desafio["challenge_token"]})
    assert resposta.status_code == 200
    return desafio["challenge_token"], resposta.json()["secret"]


def test_deveria_ativar_o_2fa_e_exibir_codigos_de_recuperacao_uma_vez_quando_codigo_for_valido(
    client: TestClient,
    criar_usuario: Callable[..., User],
    session: Session,
    settings: Settings,
    relogio: RelogioFalso,
) -> None:
    # Arrange
    usuario = criar_usuario(totp_enabled=False)
    token, segredo = _iniciar_cadastro(client, usuario)

    # Act
    resposta = client.post(
        CONFIRM, json={"challenge_token": token, "code": _codigo(segredo, relogio)}
    )

    # Assert
    corpo = resposta.json()
    assert resposta.status_code == 200
    assert corpo["access_token"]
    assert "refresh_token=" in resposta.headers["set-cookie"]
    assert len(corpo["recovery_codes"]) == 8
    session.refresh(usuario)
    assert usuario.totp_enabled is True
    armazenado: str = session.execute(
        text("SELECT totp_secret_encrypted FROM users WHERE id = :id"), {"id": usuario.id}
    ).scalar_one()
    assert armazenado != segredo
    assert segredo not in armazenado
    assert decrypt(armazenado, settings.encryption_key) == segredo
    hashes: Sequence[str] = (
        session.execute(text("SELECT code_hash FROM recovery_codes")).scalars().all()
    )
    assert not set(hashes) & set(corpo["recovery_codes"])


def test_deveria_retornar_uri_de_qr_code_no_cadastro(
    client: TestClient, criar_usuario: Callable[..., User]
) -> None:
    # Arrange
    usuario = criar_usuario(totp_enabled=False)
    desafio = _desafio(client, usuario)

    # Act
    resposta = client.post(ENROLL, json={"challenge_token": desafio["challenge_token"]})

    # Assert
    assert resposta.json()["otpauth_uri"].startswith("otpauth://totp/")


def test_deveria_recusar_codigo_totp_incorreto_no_cadastro(
    client: TestClient, criar_usuario: Callable[..., User]
) -> None:
    # Arrange
    usuario = criar_usuario(totp_enabled=False)
    token, _ = _iniciar_cadastro(client, usuario)

    # Act
    resposta = client.post(CONFIRM, json={"challenge_token": token, "code": "000000"})

    # Assert
    assert resposta.status_code == 401
    assert _sem_tokens(resposta)


def test_deveria_manter_o_2fa_inativo_apos_falha(
    client: TestClient, criar_usuario: Callable[..., User], session: Session
) -> None:
    # Arrange
    usuario = criar_usuario(totp_enabled=False)
    token, _ = _iniciar_cadastro(client, usuario)

    # Act
    client.post(CONFIRM, json={"challenge_token": token, "code": "000000"})

    # Assert
    session.refresh(usuario)
    assert usuario.totp_enabled is False


def test_deveria_recusar_o_cadastro_quando_usuario_ja_tem_2fa_ativo(
    client: TestClient, criar_usuario: Callable[..., User], com_totp: Callable[[User], str]
) -> None:
    # Arrange
    usuario = criar_usuario()
    com_totp(usuario)
    desafio = _desafio(client, usuario)

    # Act
    resposta = client.post(ENROLL, json={"challenge_token": desafio["challenge_token"]})

    # Assert
    assert resposta.status_code == 401


# endregion

# region Verificação no login


def _verificar(client: TestClient, token: str, codigo: str):  # type: ignore[no-untyped-def]
    return client.post(LOGIN_2FA, json={"challenge_token": token, "code": codigo})


def test_deveria_concluir_o_login_quando_profissional_enviar_codigo_totp_valido(
    client: TestClient,
    criar_usuario: Callable[..., User],
    com_totp: Callable[[User], str],
    relogio: RelogioFalso,
) -> None:
    # Arrange
    usuario = criar_usuario(role=Role.PROFISSIONAL)
    segredo = com_totp(usuario)
    desafio = _desafio(client, usuario)

    # Act
    resposta = _verificar(client, desafio["challenge_token"], _codigo(segredo, relogio))

    # Assert
    assert desafio["status"] == "mfa_required"
    assert resposta.status_code == 200
    assert resposta.json()["access_token"]
    assert "httponly" in resposta.headers["set-cookie"].lower()


def test_deveria_concluir_o_login_quando_admin_enviar_codigo_totp_valido(
    client: TestClient,
    criar_usuario: Callable[..., User],
    com_totp: Callable[[User], str],
    relogio: RelogioFalso,
) -> None:
    # Arrange
    usuario = criar_usuario(role=Role.ADMIN)
    segredo = com_totp(usuario)
    desafio = _desafio(client, usuario)

    # Act
    resposta = _verificar(client, desafio["challenge_token"], _codigo(segredo, relogio))

    # Assert
    assert resposta.status_code == 200
    assert resposta.json()["access_token"]


def test_deveria_recusar_codigo_totp_ja_utilizado(
    client: TestClient,
    criar_usuario: Callable[..., User],
    com_totp: Callable[[User], str],
    relogio: RelogioFalso,
) -> None:
    # Arrange
    usuario = criar_usuario()
    segredo = com_totp(usuario)
    codigo = _codigo(segredo, relogio)
    _verificar(client, _desafio(client, usuario)["challenge_token"], codigo)

    # Act
    reuso = _verificar(client, _desafio(client, usuario)["challenge_token"], codigo)

    # Assert
    assert reuso.status_code == 401
    assert _sem_tokens(reuso)


def test_deveria_recusar_token_temporario_expirado(
    client: TestClient,
    criar_usuario: Callable[..., User],
    com_totp: Callable[[User], str],
    relogio: RelogioFalso,
) -> None:
    # Arrange
    usuario = criar_usuario()
    segredo = com_totp(usuario)
    desafio = _desafio(client, usuario)
    relogio.avancar(minutes=6)

    # Act
    resposta = _verificar(client, desafio["challenge_token"], _codigo(segredo, relogio))

    # Assert
    assert resposta.status_code == 401


def test_deveria_recusar_token_temporario_de_outra_etapa(
    client: TestClient,
    criar_usuario: Callable[..., User],
    com_totp: Callable[[User], str],
    relogio: RelogioFalso,
) -> None:
    # Arrange
    usuario = criar_usuario(totp_enabled=False)
    desafio_cadastro = _desafio(client, usuario)
    segredo = com_totp(usuario)

    # Act
    resposta = _verificar(client, desafio_cadastro["challenge_token"], _codigo(segredo, relogio))

    # Assert
    assert resposta.status_code == 401


def test_deveria_bloquear_apos_cinco_codigos_incorretos(
    client: TestClient,
    criar_usuario: Callable[..., User],
    com_totp: Callable[[User], str],
    relogio: RelogioFalso,
) -> None:
    # Arrange
    usuario = criar_usuario()
    segredo = com_totp(usuario)
    desafio = _desafio(client, usuario)
    for _ in range(5):
        _verificar(client, desafio["challenge_token"], "000000")

    # Act
    com_codigo_certo = _verificar(client, desafio["challenge_token"], _codigo(segredo, relogio))
    novo_login = client.post(LOGIN, json={"email": usuario.email, "password": SENHA})

    # Assert
    assert com_codigo_certo.status_code == 401
    assert novo_login.status_code == 401


# endregion

# region Recuperação


def _codigos_de_recuperacao(client: TestClient, usuario: User, relogio: RelogioFalso) -> list[str]:
    token, segredo = _iniciar_cadastro(client, usuario)
    resposta = client.post(
        CONFIRM, json={"challenge_token": token, "code": _codigo(segredo, relogio)}
    )
    return resposta.json()["recovery_codes"]  # type: ignore[no-any-return]


def test_deveria_concluir_o_login_com_codigo_de_recuperacao_valido(
    client: TestClient, criar_usuario: Callable[..., User], relogio: RelogioFalso
) -> None:
    # Arrange
    usuario = criar_usuario(totp_enabled=False)
    codigos = _codigos_de_recuperacao(client, usuario, relogio)

    # Act
    resposta = _verificar(client, _desafio(client, usuario)["challenge_token"], codigos[0])

    # Assert
    assert resposta.status_code == 200
    assert resposta.json()["access_token"]


def test_deveria_recusar_codigo_de_recuperacao_reutilizado(
    client: TestClient, criar_usuario: Callable[..., User], relogio: RelogioFalso
) -> None:
    # Arrange
    usuario = criar_usuario(totp_enabled=False)
    codigos = _codigos_de_recuperacao(client, usuario, relogio)
    _verificar(client, _desafio(client, usuario)["challenge_token"], codigos[0])

    # Act
    reuso = _verificar(client, _desafio(client, usuario)["challenge_token"], codigos[0])

    # Assert
    assert reuso.status_code == 401


# endregion
