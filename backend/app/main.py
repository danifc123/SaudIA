"""Ponto de entrada da API do SaudIA."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.access_log import register_access_log


def create_app() -> FastAPI:
    """Cria a aplicação FastAPI com rotas e middlewares. Retorna a instância configurada."""
    app = FastAPI(title="SaudIA")
    register_access_log(app)

    @app.get("/health")
    def health() -> dict[str, str]:
        """Informa que o processo está no ar, sem tocar no banco nem expor detalhes internos."""
        return {"status": "ok"}

    @app.exception_handler(OperationalError)
    def banco_indisponivel(_: Request, __: OperationalError) -> JSONResponse:
        """Responde 503 genérico, sem detalhes de conexão, quando o banco não responde."""
        return JSONResponse(status_code=503, content={"detail": "Serviço indisponível"})

    return app


app = create_app()
