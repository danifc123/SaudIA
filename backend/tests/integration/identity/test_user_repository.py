import pytest
from sqlalchemy.orm import Session

from app.modules.identity.models import Role
from app.modules.identity.repositories.user_repository import (
    DuplicateEmailError,
    UserRepository,
)


def _criar(repositorio: UserRepository, email: str):  # type: ignore[no-untyped-def]
    return repositorio.add(
        email=email, name="Usuária Fictícia", password_hash="hash-ficticio", role=Role.PROFISSIONAL
    )


def test_deveria_recusar_email_duplicado_ignorando_maiusculas_e_minusculas(
    session: Session,
) -> None:
    # Arrange
    repositorio = UserRepository(session)
    _criar(repositorio, "ana@exemplo.test")

    # Act / Assert
    with pytest.raises(DuplicateEmailError):
        _criar(repositorio, "  ANA@Exemplo.Test ")


def test_deveria_encontrar_usuario_por_email_ignorando_maiusculas_e_espacos(
    session: Session,
) -> None:
    # Arrange
    repositorio = UserRepository(session)
    criado = _criar(repositorio, "Bia@Exemplo.Test")

    # Act
    encontrado = repositorio.get_by_email("  bia@exemplo.test ")

    # Assert
    assert encontrado is not None
    assert encontrado.id == criado.id
    assert encontrado.email == "bia@exemplo.test"


def test_deveria_retornar_nada_quando_email_nao_existe(session: Session) -> None:
    # Arrange
    repositorio = UserRepository(session)

    # Act
    encontrado = repositorio.get_by_email("ninguem@exemplo.test")

    # Assert
    assert encontrado is None
