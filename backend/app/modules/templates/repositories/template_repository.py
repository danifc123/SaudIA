"""Acesso a dados de modelos. Todo acesso é filtrado pelo dono (segunda camada, além da RLS)."""

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.templates.models import Template

NAME_INDEX = "uq_templates_owner_name"


class DuplicateTemplateNameError(Exception):
    """O profissional já tem um modelo com este nome."""


def _translate(error: IntegrityError) -> Exception:
    """Nome repetido vira DuplicateTemplateNameError; qualquer outra violação segue como está."""
    diag = getattr(error.orig, "diag", None)
    if getattr(diag, "constraint_name", None) == NAME_INDEX:
        return DuplicateTemplateNameError()
    return error


class TemplateRepository:
    """Persistência de modelos, sempre restrita ao dono informado."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, template: Template) -> Template:
        """Grava o modelo novo. Levanta DuplicateTemplateNameError se o nome já existir."""
        try:
            with self._session.begin_nested():  # nome recusado não invalida a transação
                self._session.add(template)
        except IntegrityError as error:
            raise _translate(error) from error
        return template

    def get(self, owner_id: uuid.UUID, template_id: uuid.UUID) -> Template | None:
        """Busca um modelo do dono. Retorna o registro ou None (inclusive de outro dono)."""
        query = select(Template).where(Template.id == template_id, Template.owner_id == owner_id)
        return self._session.execute(query).scalar_one_or_none()

    def get_for_update(self, owner_id: uuid.UUID, template_id: uuid.UUID) -> Template | None:
        """Como `get`, mas trava a linha até o fim da transação (transições de estado)."""
        query = (
            select(Template)
            .where(Template.id == template_id, Template.owner_id == owner_id)
            .with_for_update()
        )
        return self._session.execute(query).scalar_one_or_none()

    def list_by_owner(
        self, owner_id: uuid.UUID, *, status: str | None, limit: int, offset: int
    ) -> list[Template]:
        """Lista os modelos do dono por nome, com filtro opcional de estado."""
        statement = select(Template).where(Template.owner_id == owner_id)
        if status:
            statement = statement.where(Template.status == status)
        statement = statement.order_by(Template.name, Template.id).limit(limit).offset(offset)
        return list(self._session.scalars(statement))

    def update_name(self, template: Template, name: str) -> None:
        """Renomeia. Levanta DuplicateTemplateNameError se o nome já existir (nada muda)."""
        try:
            with self._session.begin_nested():
                template.name = name
        except IntegrityError as error:
            raise _translate(error) from error

    def clear_original(self, template: Template) -> None:
        """Apaga só o PDF original e atualiza o indicador `has_original`."""
        template.original_encrypted = None
        self._session.flush()
        self._session.expire(template, ["has_original"])

    def save(self, template: Template) -> None:
        """Grava alterações que não afetam a unicidade do nome."""
        self._session.flush()

    def delete(self, template: Template) -> None:
        """Remove definitivamente o modelo (estrutura e PDF original)."""
        self._session.delete(template)
        self._session.flush()
