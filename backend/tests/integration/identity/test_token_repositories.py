import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.modules.identity.models import Role, User
from app.modules.identity.repositories.recovery_code_repository import RecoveryCodeRepository
from app.modules.identity.repositories.refresh_token_repository import RefreshTokenRepository
from app.modules.identity.repositories.user_repository import UserRepository

AGORA = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)


def _usuario(session: Session) -> User:
    return UserRepository(session).add(
        email=f"{uuid.uuid4().hex[:8]}@exemplo.test",
        name="Usuária Fictícia",
        password_hash="hash-ficticio",
        role=Role.PROFISSIONAL,
    )


def test_deveria_revogar_toda_a_familia_quando_token_trocado_for_reutilizado(
    session: Session,
) -> None:
    # Arrange
    usuario = _usuario(session)
    repositorio = RefreshTokenRepository(session)
    familia = uuid.uuid4()
    primeiro = repositorio.add(usuario.id, familia, "hash-1", AGORA + timedelta(days=7))
    segundo = repositorio.add(usuario.id, familia, "hash-2", AGORA + timedelta(days=7))
    outra_familia = repositorio.add(usuario.id, uuid.uuid4(), "hash-3", AGORA + timedelta(days=7))

    # Act
    repositorio.mark_replaced(primeiro, segundo.id, AGORA)
    repositorio.revoke_family(familia, AGORA)

    # Assert
    assert primeiro.revoked_at == AGORA
    assert primeiro.replaced_by == segundo.id
    assert segundo.revoked_at == AGORA
    assert outra_familia.revoked_at is None


def test_deveria_encontrar_refresh_token_pelo_hash(session: Session) -> None:
    # Arrange
    usuario = _usuario(session)
    repositorio = RefreshTokenRepository(session)
    criado = repositorio.add(usuario.id, uuid.uuid4(), "hash-busca", AGORA + timedelta(days=7))

    # Act
    encontrado = repositorio.get_by_hash("hash-busca")
    ausente = repositorio.get_by_hash("hash-inexistente")

    # Assert
    assert encontrado is not None
    assert encontrado.id == criado.id
    assert ausente is None


def test_deveria_revogar_todos_os_tokens_do_usuario(session: Session) -> None:
    # Arrange
    usuario = _usuario(session)
    repositorio = RefreshTokenRepository(session)
    a = repositorio.add(usuario.id, uuid.uuid4(), "hash-a", AGORA + timedelta(days=7))
    b = repositorio.add(usuario.id, uuid.uuid4(), "hash-b", AGORA + timedelta(days=7))

    # Act
    repositorio.revoke_all_for_user(usuario.id, AGORA)

    # Assert
    assert a.revoked_at == AGORA
    assert b.revoked_at == AGORA


def test_deveria_consumir_codigo_de_recuperacao_uma_unica_vez(session: Session) -> None:
    # Arrange
    usuario = _usuario(session)
    repositorio = RecoveryCodeRepository(session)
    repositorio.replace_all(usuario.id, ["hash-x", "hash-y"])

    # Act
    primeiro_uso = repositorio.consume(usuario.id, "hash-x", AGORA)
    segundo_uso = repositorio.consume(usuario.id, "hash-x", AGORA)

    # Assert
    assert primeiro_uso is True
    assert segundo_uso is False


def test_deveria_substituir_codigos_antigos_ao_gerar_novos(session: Session) -> None:
    # Arrange
    usuario = _usuario(session)
    repositorio = RecoveryCodeRepository(session)
    repositorio.replace_all(usuario.id, ["hash-velho"])

    # Act
    repositorio.replace_all(usuario.id, ["hash-novo"])

    # Assert
    assert repositorio.consume(usuario.id, "hash-velho", AGORA) is False
    assert repositorio.consume(usuario.id, "hash-novo", AGORA) is True
