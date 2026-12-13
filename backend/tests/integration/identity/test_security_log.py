import logging
from collections.abc import Callable

import pyotp
import pytest
from fastapi.testclient import TestClient

from app.modules.identity.models import User
from tests.support.clock import RelogioFalso

SENHA = "senha-ficticia-123"
SENHA_ERRADA = "senha-errada-ficticia-9"


def _mensagens_de_seguranca(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "saudia.security"]


def _nao_contem(caplog: pytest.LogCaptureFixture, *valores: str) -> None:
    for valor in valores:
        assert valor not in caplog.text, "valor sensível apareceu no log"


def test_deveria_registrar_login_sem_senha_nem_tokens(
    client: TestClient, criar_usuario: Callable[..., User], caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    usuario = criar_usuario()
    caplog.set_level(logging.DEBUG)

    # Act
    falha = client.post(
        "/api/v1/auth/login", json={"email": usuario.email, "password": SENHA_ERRADA}
    )
    sucesso = client.post("/api/v1/auth/login", json={"email": usuario.email, "password": SENHA})

    # Assert
    eventos = _mensagens_de_seguranca(caplog)
    assert falha.status_code == 401
    assert any("event=login_failed" in m for m in eventos)
    assert any("event=login_password_ok" in m and str(usuario.id) in m for m in eventos)
    _nao_contem(caplog, SENHA, SENHA_ERRADA, usuario.email, sucesso.json()["challenge_token"])


def test_deveria_registrar_2fa_sem_codigo_nem_segredo(
    client: TestClient,
    criar_usuario: Callable[..., User],
    com_totp: Callable[[User], str],
    relogio: RelogioFalso,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    usuario = criar_usuario()
    segredo = com_totp(usuario)
    caplog.set_level(logging.DEBUG)
    desafio = client.post("/api/v1/auth/login", json={"email": usuario.email, "password": SENHA})
    token = desafio.json()["challenge_token"]
    codigo = pyotp.TOTP(segredo).at(relogio.agora)

    # Act
    client.post("/api/v1/auth/login/2fa", json={"challenge_token": token, "code": "000000"})
    ok = client.post("/api/v1/auth/login/2fa", json={"challenge_token": token, "code": codigo})

    # Assert
    eventos = _mensagens_de_seguranca(caplog)
    assert any("event=2fa_failed" in m for m in eventos)
    assert any("event=2fa_ok" in m for m in eventos)
    _nao_contem(caplog, segredo, codigo, "000000", token, ok.json()["access_token"])


def test_deveria_registrar_refresh_sem_token(
    client: TestClient,
    criar_usuario: Callable[..., User],
    autenticar: Callable[[User], dict[str, str]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    sessao = autenticar(criar_usuario())
    bruto = sessao["Cookie"].split("=", 1)[1]
    caplog.set_level(logging.DEBUG)

    # Act
    novo = client.post("/api/v1/auth/refresh", headers={"Cookie": sessao["Cookie"]})
    reuso = client.post("/api/v1/auth/refresh", headers={"Cookie": sessao["Cookie"]})

    # Assert
    eventos = _mensagens_de_seguranca(caplog)
    assert reuso.status_code == 401
    assert any("event=refresh_ok" in m for m in eventos)
    assert any("event=refresh_reuse_detected" in m for m in eventos)
    _nao_contem(
        caplog,
        bruto,
        novo.cookies["refresh_token"],
        novo.json()["access_token"],
        sessao["Authorization"].removeprefix("Bearer "),
    )
