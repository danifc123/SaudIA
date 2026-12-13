"""Acesso a dados de usuários. Único ponto do módulo que consulta a tabela users."""

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.identity.models import Role, User


class DuplicateEmailError(Exception):
    """Já existe uma conta com este e-mail."""


def normalize_email(email: str) -> str:
    """Remove espaços e converte para minúsculas. Retorna o e-mail normalizado."""
    return email.strip().lower()


class UserRepository:
    """Persistência de usuários."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # region Consultas

    def get_by_email(self, email: str) -> User | None:
        """Busca por e-mail, sem diferenciar maiúsculas. Retorna o usuário ou None."""
        query = select(User).where(User.email == normalize_email(email))
        return self._session.execute(query).scalar_one_or_none()

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Busca por identificador. Retorna o usuário ou None."""
        return self._session.get(User, user_id)

    def list_all(self) -> list[User]:
        """Lista todas as contas por e-mail. Retorna a lista de usuários."""
        return list(self._session.scalars(select(User).order_by(User.email)))

    # endregion

    # region Escrita

    def add(self, *, email: str, name: str, password_hash: str, role: Role) -> User:
        """Cria a conta. Levanta DuplicateEmailError se o e-mail já existir. Retorna o usuário."""
        user = User(
            email=normalize_email(email), name=name, password_hash=password_hash, role=role.value
        )
        try:
            with self._session.begin_nested():
                self._session.add(user)
        except IntegrityError as error:
            raise DuplicateEmailError from error
        return user

    # endregion
