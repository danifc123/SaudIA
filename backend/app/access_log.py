"""Log de acesso com metadados apenas: nunca registra corpo, cabeçalhos ou parâmetros."""

import logging
import time
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

logger = logging.getLogger("saudia.access")


def configure_access_logger() -> None:
    """Garante que o logger de acesso emita INFO em stderr, uma única vez (idempotente)."""
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        logger.addHandler(handler)


def register_access_log(app: FastAPI) -> None:
    """Registra no app um middleware que loga método, rota, status e duração.

    Só o caminho (sem query string) é registrado, pois parâmetros podem conter dados pessoais.
    """
    configure_access_logger()

    @app.middleware("http")
    async def log_access(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        inicio = time.perf_counter()
        resposta = await call_next(request)
        duracao_ms = (time.perf_counter() - inicio) * 1000
        logger.info(
            "%s %s -> %d (%.1f ms)",
            request.method,
            request.url.path,
            resposta.status_code,
            duracao_ms,
        )
        return resposta
