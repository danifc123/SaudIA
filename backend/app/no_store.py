"""Impede cache de respostas que carregam dado pessoal (inclusive as de erro)."""

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response


def _under_prefix(path: str, prefixes: tuple[str, ...]) -> bool:
    """Diz se o caminho é o prefixo ou está abaixo dele (`/a/b` não casa com `/a/bc`)."""
    return any(path == prefix or path.startswith(f"{prefix}/") for prefix in prefixes)


def register_no_store(app: FastAPI, prefixes: tuple[str, ...]) -> None:
    """Registra um middleware que envia `Cache-Control: no-store` nas rotas sob os prefixos.

    Um middleware cobre também respostas de erro (404, 409, 422, 401), que as rotas não montam.
    """

    @app.middleware("http")
    async def add_no_store(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        resposta = await call_next(request)
        if _under_prefix(request.url.path, prefixes):
            resposta.headers["Cache-Control"] = "no-store"
        return resposta
