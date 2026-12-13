"""Acesso a dados dos códigos de recuperação do 2FA (guardados apenas em hash)."""

import uuid
from datetime import datetime

from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.modules.identity.models import RecoveryCode


class RecoveryCodeRepository:
    """Persistência dos códigos de recuperação."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def replace_all(self, user_id: uuid.UUID, code_hashes: list[str]) -> None:
        """Descarta os códigos atuais do usuário e grava o novo conjunto."""
        self._session.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user_id))
        self._session.add_all(RecoveryCode(user_id=user_id, code_hash=h) for h in code_hashes)
        self._session.flush()

    def consume(self, user_id: uuid.UUID, code_hash: str, now: datetime) -> bool:
        """Marca o código como usado se ainda estiver livre. Retorna True se foi consumido."""
        statement = (
            update(RecoveryCode)
            .where(
                RecoveryCode.user_id == user_id,
                RecoveryCode.code_hash == code_hash,
                RecoveryCode.used_at.is_(None),
            )
            .values(used_at=now)
        )
        return self._session.execute(statement).rowcount == 1  # type: ignore[attr-defined,no-any-return]
