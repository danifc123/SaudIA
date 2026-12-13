"""Ligação da aplicação com a Row-Level Security do PostgreSQL.

Toda transação da aplicação roda como o papel `saudia_app` (que não ignora RLS) e carrega o
profissional logado numa variável de transação. Sem profissional definido, o banco não devolve
nenhuma linha protegida (falha fechada).
"""

import uuid

from sqlalchemy import Connection, event, text
from sqlalchemy.orm import Session, SessionTransaction, sessionmaker

APP_ROLE = "saudia_app"
CONTEXT_KEY = "current_user_id"
_SET_CONTEXT = text("SELECT set_config('app.current_user_id', :user_id, true)")


def _apply_context(session: Session, connection: Connection) -> None:
    """Assume o papel da aplicação e aplica o profissional da sessão (se houver)."""
    connection.exec_driver_sql(f"SET LOCAL ROLE {APP_ROLE}")
    user_id = session.info.get(CONTEXT_KEY)
    if user_id is not None:
        connection.execute(_SET_CONTEXT, {"user_id": str(user_id)})


def install_rls_hooks(factory: sessionmaker[Session]) -> None:
    """Registra na fábrica o evento que prepara cada nova transação."""

    @event.listens_for(factory, "after_begin")
    def _on_begin(session: Session, _: SessionTransaction, connection: Connection) -> None:
        _apply_context(session, connection)


def bind_current_user(session: Session, user_id: uuid.UUID) -> None:
    """Define o profissional da sessão, valendo já na transação atual e nas próximas."""
    session.info[CONTEXT_KEY] = user_id
    session.execute(_SET_CONTEXT, {"user_id": str(user_id)})
