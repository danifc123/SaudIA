from collections.abc import Callable

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.cli import run
from app.config import Settings
from app.modules.identity.models import RecoveryCode, Role, User
from app.modules.identity.repositories.user_repository import UserRepository
from app.modules.identity.services.session_service import SessionService
from app.shared.security import verify_password

SENHA_VALIDA = "senha-ficticia-123"


def _executar(
    session: Session, settings: Settings, argv: list[str], senha: str = SENHA_VALIDA
) -> int:
    return run(argv, session=session, read_password=lambda _: senha)


def test_deveria_criar_admin_com_senha_somente_em_hash(
    session: Session, settings: Settings
) -> None:
    # Arrange
    argv = ["create-admin", "--email", "Admin@Exemplo.Test", "--name", "Admin Fictício"]

    # Act
    codigo = _executar(session, settings, argv)

    # Assert
    admin = UserRepository(session).get_by_email("admin@exemplo.test")
    assert codigo == 0
    assert admin is not None
    assert admin.role == Role.ADMIN.value
    assert admin.status == "active"
    assert admin.password_hash != SENHA_VALIDA
    assert verify_password(admin.password_hash, SENHA_VALIDA)


def test_deveria_falhar_quando_email_existir(
    session: Session,
    settings: Settings,
    criar_usuario: Callable[..., User],
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Arrange
    existente = criar_usuario(email="ja@exemplo.test")
    hash_original = existente.password_hash
    argv = ["create-admin", "--email", "ja@exemplo.test", "--name", "Outro"]

    # Act
    codigo = _executar(session, settings, argv, senha="outra-senha-ficticia-1")

    # Assert
    session.refresh(existente)
    assert codigo == 1
    assert "Já existe" in capsys.readouterr().err
    assert existente.password_hash == hash_original


def test_deveria_falhar_com_senha_curta(session: Session, settings: Settings) -> None:
    # Arrange
    argv = ["create-admin", "--email", "curta@exemplo.test", "--name", "Admin"]

    # Act
    codigo = _executar(session, settings, argv, senha="curta")

    # Assert
    assert codigo == 1
    assert UserRepository(session).get_by_email("curta@exemplo.test") is None


def test_deveria_invalidar_o_2fa_e_revogar_sessoes_do_admin_pelo_cli(
    session: Session,
    settings: Settings,
    criar_usuario: Callable[..., User],
    com_totp: Callable[[User], str],
) -> None:
    # Arrange
    admin = criar_usuario(role=Role.ADMIN)
    com_totp(admin)
    emitida = SessionService(session, settings).issue_session(admin)

    # Act
    codigo = _executar(session, settings, ["reset-2fa", "--email", admin.email])

    # Assert
    session.refresh(admin)
    assert codigo == 0
    assert admin.totp_enabled is False
    assert admin.totp_secret_encrypted is None
    assert session.scalars(select(RecoveryCode).where(RecoveryCode.user_id == admin.id)).all() == []
    proximo = SessionService(session, settings).authenticate(admin.email, SENHA_VALIDA)
    assert proximo.status.value == "mfa_enrollment_required"
    from app.modules.identity.services.session_service import InvalidSessionError

    with pytest.raises(InvalidSessionError):
        SessionService(session, settings).refresh(emitida.refresh_token)


def test_deveria_falhar_quando_email_nao_existir_no_reset_2fa(
    session: Session, settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    # Arrange / Act
    codigo = _executar(session, settings, ["reset-2fa", "--email", "ninguem@exemplo.test"])

    # Assert
    assert codigo == 1
    assert "não encontrada" in capsys.readouterr().err
