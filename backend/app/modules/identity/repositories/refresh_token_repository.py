"""Acesso a dados dos refresh tokens (guardados apenas em hash)."""

import uuid
from datetime import datetime

from sqlalchemy import and_, select, update
from sqlalchemy.orm import Session

from app.modules.identity.models import RefreshToken


class RefreshTokenRepository:
    """Persistência de refresh tokens e de suas famílias de rotação."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(
        self, user_id: uuid.UUID, family_id: uuid.UUID, token_hash: str, expires_at: datetime
    ) -> RefreshToken:
        """Registra um novo token. Retorna o registro criado."""
        token = RefreshToken(
            user_id=user_id, family_id=family_id, token_hash=token_hash, expires_at=expires_at
        )
        self._session.add(token)
        self._session.flush()
        return token

    def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        """Busca pelo hash do token. Retorna o registro ou None."""
        query = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        return self._session.execute(query).scalar_one_or_none()

    def mark_replaced(self, token: RefreshToken, replaced_by: uuid.UUID, now: datetime) -> None:
        """Marca o token como trocado (rotação): fica revogado e aponta para o sucessor."""
        token.revoked_at = now
        token.replaced_by = replaced_by
        self._session.flush()

    def revoke_family(self, family_id: uuid.UUID, now: datetime) -> None:
        """Revoga todos os tokens ainda ativos da família (reuso detectado)."""
        self._revoke(RefreshToken.family_id == family_id, now)

    def revoke_all_for_user(
        self, user_id: uuid.UUID, now: datetime, *, keep_family: uuid.UUID | None = None
    ) -> None:
        """Revoga os tokens ativos do usuário (suspensão, troca de senha, reset).

        `keep_family` preserva a sessão de uma família (a que está trocando a senha).
        """
        criterio = RefreshToken.user_id == user_id
        if keep_family is not None:
            criterio = and_(criterio, RefreshToken.family_id != keep_family)
        self._revoke(criterio, now)

    def _revoke(self, criterio: object, now: datetime) -> None:
        """Aplica a revogação aos tokens ativos que atendem ao critério."""
        statement = (
            update(RefreshToken)
            .where(criterio, RefreshToken.revoked_at.is_(None))  # type: ignore[arg-type]
            .values(revoked_at=now)
        )
        self._session.execute(statement)
        self._session.expire_all()  # objetos já carregados passam a refletir a revogação
