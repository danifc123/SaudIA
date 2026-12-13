from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.identity.models import RecoveryCode, Role, User, UserStatus
from app.modules.identity.repositories.user_repository import UserRepository
from app.shared.security import verify_password

USUARIOS = "/api/v1/users"
SENHA = "senha-ficticia-123"
TEMPORARIA = "senha-temporaria-456"
Autenticar = Callable[[User], dict[str, str]]


def _dados(email: str = "nova@exemplo.test") -> dict[str, str]:
    return {"email": email, "name": "Profissional Fictícia", "temporary_password": TEMPORARIA}


# region Criação


def test_deveria_criar_profissional_quando_admin_enviar_dados_validos(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar, session: Session
) -> None:
    # Arrange
    cabecalho = autenticar(criar_usuario(role=Role.ADMIN))

    # Act
    resposta = client.post(USUARIOS, json=_dados("Nova@Exemplo.Test"), headers=cabecalho)

    # Assert
    corpo = resposta.json()
    assert resposta.status_code == 201
    assert set(corpo) == {"id", "email", "name", "role", "status", "totp_enabled"}
    assert corpo["email"] == "nova@exemplo.test"
    assert corpo["role"] == "profissional"
    assert corpo["totp_enabled"] is False
    criado = UserRepository(session).get_by_email("nova@exemplo.test")
    assert criado is not None
    assert criado.must_change_password is True
    assert verify_password(criado.password_hash, TEMPORARIA)
    primeiro_login = client.post(
        "/api/v1/auth/login", json={"email": criado.email, "password": TEMPORARIA}
    )
    assert primeiro_login.json()["status"] == "password_change_required"


def test_deveria_retornar_409_com_email_duplicado(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    cabecalho = autenticar(criar_usuario(role=Role.ADMIN))
    criar_usuario(email="dup@exemplo.test")

    # Act
    resposta = client.post(USUARIOS, json=_dados("DUP@exemplo.test"), headers=cabecalho)

    # Assert
    assert resposta.status_code == 409


def test_deveria_retornar_422_com_senha_temporaria_curta(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    cabecalho = autenticar(criar_usuario(role=Role.ADMIN))
    dados = _dados() | {"temporary_password": "curta"}

    # Act
    resposta = client.post(USUARIOS, json=dados, headers=cabecalho)

    # Assert
    assert resposta.status_code == 422


def test_deveria_retornar_403_quando_profissional_criar_conta(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    cabecalho = autenticar(criar_usuario(role=Role.PROFISSIONAL))

    # Act
    resposta = client.post(USUARIOS, json=_dados(), headers=cabecalho)

    # Assert
    assert resposta.status_code == 403


# endregion

# region Suspensão e reativação


def test_deveria_revogar_sessoes_ao_suspender(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    cabecalho_admin = autenticar(criar_usuario(role=Role.ADMIN))
    profissional = criar_usuario()
    sessao = autenticar(profissional)

    # Act
    suspensao = client.post(f"{USUARIOS}/{profissional.id}/suspend", headers=cabecalho_admin)
    refresh = client.post("/api/v1/auth/refresh", headers={"Cookie": sessao["Cookie"]})
    login = client.post("/api/v1/auth/login", json={"email": profissional.email, "password": SENHA})

    # Assert
    assert suspensao.status_code == 200
    assert suspensao.json()["status"] == "suspended"
    assert refresh.status_code == 401
    assert login.status_code == 401


def test_deveria_permitir_login_apos_reativar(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    cabecalho_admin = autenticar(criar_usuario(role=Role.ADMIN))
    profissional = criar_usuario(status=UserStatus.SUSPENDED)

    # Act
    reativacao = client.post(f"{USUARIOS}/{profissional.id}/reactivate", headers=cabecalho_admin)
    login = client.post("/api/v1/auth/login", json={"email": profissional.email, "password": SENHA})

    # Assert
    assert reativacao.json()["status"] == "active"
    assert login.status_code == 200


def test_deveria_retornar_409_quando_admin_suspender_a_si_mesmo(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar, session: Session
) -> None:
    # Arrange
    admin = criar_usuario(role=Role.ADMIN)

    # Act
    resposta = client.post(f"{USUARIOS}/{admin.id}/suspend", headers=autenticar(admin))

    # Assert
    session.refresh(admin)
    assert resposta.status_code == 409
    assert admin.status == "active"


def test_deveria_retornar_404_quando_conta_nao_existir(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    cabecalho = autenticar(criar_usuario(role=Role.ADMIN))

    # Act
    resposta = client.post(
        f"{USUARIOS}/00000000-0000-0000-0000-000000000000/suspend", headers=cabecalho
    )

    # Assert
    assert resposta.status_code == 404


# endregion

# region Redefinições


def test_deveria_invalidar_senha_antiga_e_sessoes_ao_redefinir_senha(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    cabecalho_admin = autenticar(criar_usuario(role=Role.ADMIN))
    profissional = criar_usuario()
    sessao = autenticar(profissional)

    # Act
    resposta = client.post(
        f"{USUARIOS}/{profissional.id}/reset-password",
        json={"temporary_password": TEMPORARIA},
        headers=cabecalho_admin,
    )
    refresh = client.post("/api/v1/auth/refresh", headers={"Cookie": sessao["Cookie"]})
    antiga = client.post(
        "/api/v1/auth/login", json={"email": profissional.email, "password": SENHA}
    )
    nova = client.post(
        "/api/v1/auth/login", json={"email": profissional.email, "password": TEMPORARIA}
    )

    # Assert
    assert resposta.status_code == 200
    assert refresh.status_code == 401
    assert antiga.status_code == 401
    assert nova.json()["status"] == "password_change_required"


def test_deveria_exigir_novo_cadastro_ao_redefinir_2fa(
    client: TestClient,
    criar_usuario: Callable[..., User],
    com_totp: Callable[[User], str],
    autenticar: Autenticar,
    session: Session,
) -> None:
    # Arrange
    cabecalho_admin = autenticar(criar_usuario(role=Role.ADMIN))
    profissional = criar_usuario()
    com_totp(profissional)
    sessao = autenticar(profissional)

    # Act
    resposta = client.post(f"{USUARIOS}/{profissional.id}/reset-2fa", headers=cabecalho_admin)
    refresh = client.post("/api/v1/auth/refresh", headers={"Cookie": sessao["Cookie"]})
    login = client.post("/api/v1/auth/login", json={"email": profissional.email, "password": SENHA})

    # Assert
    assert resposta.status_code == 200
    assert resposta.json()["totp_enabled"] is False
    assert refresh.status_code == 401
    assert login.json()["status"] == "mfa_enrollment_required"
    assert session.scalars(select(RecoveryCode)).all() == []


def test_deveria_recusar_reset_de_2fa_de_admin_pela_api(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    cabecalho = autenticar(criar_usuario(role=Role.ADMIN))
    outro_admin = criar_usuario(role=Role.ADMIN)

    # Act
    resposta = client.post(f"{USUARIOS}/{outro_admin.id}/reset-2fa", headers=cabecalho)

    # Assert
    assert resposta.status_code == 403


# endregion

# region Listagem


def test_deveria_listar_contas_sem_hash_segredo_ou_tokens(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    cabecalho = autenticar(criar_usuario(role=Role.ADMIN))
    criar_usuario(email="lista@exemplo.test")

    # Act
    resposta = client.get(USUARIOS, headers=cabecalho)

    # Assert
    itens = resposta.json()
    assert resposta.status_code == 200
    assert len(itens) >= 2
    for item in itens:
        assert set(item) == {"id", "email", "name", "role", "status", "totp_enabled"}


def test_deveria_retornar_403_quando_profissional_listar_contas(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    cabecalho = autenticar(criar_usuario())

    # Act
    resposta = client.get(USUARIOS, headers=cabecalho)

    # Assert
    assert resposta.status_code == 403


# endregion

# region Troca da própria senha


def test_deveria_trocar_a_propria_senha_e_revogar_outras_sessoes(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    usuario = criar_usuario()
    atual = autenticar(usuario)
    outra = autenticar(usuario)

    # Act
    resposta = client.post(
        f"{USUARIOS}/me/password",
        json={"current_password": SENHA, "new_password": TEMPORARIA},
        headers=atual,
    )
    refresh_outra = client.post("/api/v1/auth/refresh", headers={"Cookie": outra["Cookie"]})
    refresh_atual = client.post("/api/v1/auth/refresh", headers={"Cookie": atual["Cookie"]})
    login = client.post("/api/v1/auth/login", json={"email": usuario.email, "password": TEMPORARIA})

    # Assert
    assert resposta.status_code == 204
    assert refresh_outra.status_code == 401
    assert refresh_atual.status_code == 200
    assert login.status_code == 200


def test_deveria_retornar_401_com_senha_atual_incorreta(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar, session: Session
) -> None:
    # Arrange
    usuario = criar_usuario()
    hash_original = usuario.password_hash

    # Act
    resposta = client.post(
        f"{USUARIOS}/me/password",
        json={"current_password": "errada-ficticia-1", "new_password": TEMPORARIA},
        headers=autenticar(usuario),
    )

    # Assert
    session.refresh(usuario)
    assert resposta.status_code == 401
    assert usuario.password_hash == hash_original


# endregion


def test_deveria_retornar_422_quando_nova_senha_propria_for_curta(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar, session: Session
) -> None:
    # Arrange
    usuario = criar_usuario()
    hash_original = usuario.password_hash

    # Act
    resposta = client.post(
        f"{USUARIOS}/me/password",
        json={"current_password": SENHA, "new_password": "curta"},
        headers=autenticar(usuario),
    )

    # Assert
    session.refresh(usuario)
    assert resposta.status_code == 422
    assert usuario.password_hash == hash_original
