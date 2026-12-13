from collections.abc import Callable

import pyotp
from fastapi.testclient import TestClient

from app.modules.identity.models import Role, User
from tests.support.clock import RelogioFalso

TEMPORARIA = "senha-temporaria-456"
DEFINITIVA = "senha-definitiva-789"


def test_deveria_percorrer_o_fluxo_completo_de_um_profissional(
    client: TestClient,
    criar_usuario: Callable[..., User],
    autenticar: Callable[[User], dict[str, str]],
    relogio: RelogioFalso,
) -> None:
    # Arrange
    admin = autenticar(criar_usuario(role=Role.ADMIN))
    email = "fluxo@exemplo.test"
    client.post(
        "/api/v1/users",
        json={"email": email, "name": "Profissional Fictícia", "temporary_password": TEMPORARIA},
        headers=admin,
    )

    # Act
    etapa1 = client.post("/api/v1/auth/login", json={"email": email, "password": TEMPORARIA}).json()
    etapa2 = client.post(
        "/api/v1/auth/password/change-required",
        json={"challenge_token": etapa1["challenge_token"], "new_password": DEFINITIVA},
    ).json()
    segredo = client.post(
        "/api/v1/auth/2fa/enroll", json={"challenge_token": etapa2["challenge_token"]}
    ).json()["secret"]
    confirmado = client.post(
        "/api/v1/auth/2fa/confirm",
        json={
            "challenge_token": etapa2["challenge_token"],
            "code": pyotp.TOTP(segredo).at(relogio.agora),
        },
    )
    relogio.avancar(seconds=60)
    etapa3 = client.post("/api/v1/auth/login", json={"email": email, "password": DEFINITIVA}).json()
    sessao = client.post(
        "/api/v1/auth/login/2fa",
        json={
            "challenge_token": etapa3["challenge_token"],
            "code": pyotp.TOTP(segredo).at(relogio.agora),
        },
    )
    cookie = {"Cookie": f"refresh_token={sessao.cookies['refresh_token']}"}
    renovado = client.post("/api/v1/auth/refresh", headers=cookie)
    cookie_novo = {"Cookie": f"refresh_token={renovado.cookies['refresh_token']}"}
    saida = client.post("/api/v1/auth/logout", headers=cookie_novo)
    depois = client.post("/api/v1/auth/refresh", headers=cookie_novo)

    # Assert
    assert [etapa1["status"], etapa2["status"], etapa3["status"]] == [
        "password_change_required",
        "mfa_enrollment_required",
        "mfa_required",
    ]
    assert confirmado.status_code == 200
    assert len(confirmado.json()["recovery_codes"]) == 8
    assert sessao.status_code == 200
    assert renovado.status_code == 200
    assert saida.status_code == 204
    assert depois.status_code == 401
