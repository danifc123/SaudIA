"""Ponto de entrada da API do SaudIA."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.access_log import register_access_log
from app.dependencies import get_settings
from app.modules.identity.routers.ai_credentials import router as ai_credentials_router
from app.modules.identity.routers.auth import router as auth_router
from app.modules.identity.routers.users import router as users_router
from app.modules.integrations.routers.google_drive import router as google_drive_router
from app.modules.patients.routers.patients import router as patients_router
from app.modules.reports.routers.report_export import router as report_export_router
from app.modules.reports.routers.reports import router as reports_router
from app.modules.templates.routers.template_assets import router as template_assets_router
from app.modules.templates.routers.templates import router as templates_router
from app.no_store import register_no_store
from app.shared.jobs.router import router as jobs_router
from app.shared.security_log import configure_security_logger


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Valida as configurações na subida: em produção, segredo fraco impede o início."""
    get_settings()
    yield


def create_app() -> FastAPI:
    """Cria a aplicação FastAPI com rotas e middlewares. Retorna a instância configurada."""
    app = FastAPI(title="SaudIA", lifespan=lifespan)
    register_access_log(app)
    register_no_store(app, ("/api/v1/ai-credential", "/api/v1/patients", "/api/v1/templates"))
    configure_security_logger()
    app.include_router(ai_credentials_router)
    app.include_router(auth_router)
    app.include_router(users_router)
    app.include_router(google_drive_router)
    app.include_router(patients_router)
    app.include_router(reports_router)
    app.include_router(report_export_router)
    app.include_router(templates_router)
    app.include_router(template_assets_router)
    app.include_router(jobs_router)

    @app.get("/health")
    def health() -> dict[str, str]:
        """Informa que o processo está no ar, sem tocar no banco nem expor detalhes internos."""
        return {"status": "ok"}

    @app.exception_handler(RequestValidationError)
    def corpo_invalido(_: Request, erro: RequestValidationError) -> JSONResponse:
        """Responde 422 só com local e motivo, sem repetir o valor enviado (pode ser sensível)."""
        detalhes = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in erro.errors()]
        return JSONResponse(status_code=422, content={"detail": detalhes})

    @app.exception_handler(OperationalError)
    def banco_indisponivel(_: Request, __: OperationalError) -> JSONResponse:
        """Responde 503 genérico, sem detalhes de conexão, quando o banco não responde."""
        return JSONResponse(status_code=503, content={"detail": "Serviço indisponível"})

    return app


app = create_app()
