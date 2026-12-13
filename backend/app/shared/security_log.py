"""Log de eventos de segurança: só evento, resultado e identificador do usuário.

Nunca recebe e-mail, senha, token, código 2FA ou segredo; a trilha formal fica no `compliance`.
"""

import logging
import uuid

logger = logging.getLogger("saudia.security")


def configure_security_logger() -> None:
    """Garante que o logger de segurança emita INFO em stderr, uma única vez (idempotente)."""
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        logger.addHandler(handler)


def log_security_event(event: str, *, result: str, user_id: uuid.UUID | None = None) -> None:
    """Registra um evento de segurança. `user_id` é None quando a conta não é conhecida."""
    logger.info("event=%s result=%s user=%s", event, result, user_id or "-")
