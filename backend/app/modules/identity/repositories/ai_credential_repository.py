"""Acesso a dados da credencial de IA. Todo acesso é filtrado pelo dono (além da RLS)."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.identity.models import AICredential


class AICredentialRepository:
    """Persistência da credencial de IA, sempre restrita ao dono informado."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, owner_id: uuid.UUID) -> AICredential | None:
        """Busca a credencial do dono. Retorna o registro ou None."""
        query = select(AICredential).where(AICredential.owner_id == owner_id)
        return self._session.execute(query).scalar_one_or_none()

    def save(self, credential: AICredential) -> AICredential:
        """Insere ou atualiza a credencial. Retorna o registro gravado."""
        self._session.add(credential)
        self._session.flush()
        return credential

    def delete(self, credential: AICredential) -> None:
        """Remove a credencial (e com ela a chave cifrada)."""
        self._session.delete(credential)
        self._session.flush()
