import uuid
from collections.abc import Callable
from typing import Annotated, Any

import pytest
from fastapi import Depends, FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.main import create_app
from app.modules.identity.models import Role, User
from app.modules.identity.services.authorization import (
    get_current_user,
    get_session_service,
    require_roles,
)

# O retorno do Google chega sem login: o profissional é identificado pelo `state` assinado.
CALLBACK_DO_DRIVE = "/api/v1/integrations/google-drive/callback"
ROTAS_PUBLICAS = ("/health", "/api/v1/auth/", CALLBACK_DO_DRIVE)


def _usuario(role: Role) -> User:
    return User(id=uuid.uuid4(), email="x@exemplo.test", name="Fictício", role=role.value)


def _app_com_rotas_de_teste() -> FastAPI:
    app = create_app()
    app.dependency_overrides[get_session_service] = lambda: None  # sem banco nos testes unitários

    @app.get("/rota-protegida-de-teste")
    def protegida(usuario: Annotated[User, Depends(get_current_user)]) -> dict[str, str]:
        return {"role": usuario.role}

    @app.get("/rota-de-admin-de-teste")
    def so_admin(
        usuario: Annotated[User, Depends(require_roles(Role.ADMIN))],
    ) -> dict[str, str]:
        return {"role": usuario.role}

    @app.get("/rota-clinica-de-teste")
    def clinica(
        usuario: Annotated[User, Depends(require_roles(Role.PROFISSIONAL))],
    ) -> dict[str, str]:
        return {"role": usuario.role}

    return app


def _como(app: FastAPI, role: Role) -> TestClient:
    app.dependency_overrides[get_current_user] = lambda: _usuario(role)
    return TestClient(app)


def _rotas(app: FastAPI) -> list[APIRoute]:
    """Todas as rotas de API da aplicação, inclusive as de routers incluídos."""
    rotas: list[APIRoute] = []
    for rota in app.routes:
        if isinstance(rota, APIRoute):
            rotas.append(rota)
        elif hasattr(rota, "original_router"):
            rotas.extend(r for r in rota.original_router.routes if isinstance(r, APIRoute))
    return rotas


def _dependencias(dependant: Any) -> list[Callable[..., Any]]:
    calls = [dependant.call]
    for sub in dependant.dependencies:
        calls.extend(_dependencias(sub))
    return calls


def test_deveria_retornar_401_em_rota_protegida_sem_token_e_manter_publicas_saude_e_login() -> None:
    # Arrange
    cliente = TestClient(_app_com_rotas_de_teste())

    # Act
    protegida = cliente.get("/rota-protegida-de-teste")
    saude = cliente.get("/health")

    # Assert
    assert protegida.status_code == 401
    assert saude.status_code == 200


def test_deveria_proteger_toda_rota_de_negocio_registrada_na_aplicacao() -> None:
    # Arrange
    app = create_app()

    # Act
    assert any(r.path.startswith("/api/v1/auth/") for r in _rotas(app))
    sem_protecao = [
        rota.path
        for rota in _rotas(app)
        if not rota.path.startswith(ROTAS_PUBLICAS)
        and get_current_user not in _dependencias(rota.dependant)
    ]

    # Assert
    assert sem_protecao == []


def test_deveria_aceitar_admin_em_rota_de_admin() -> None:
    # Arrange
    cliente = _como(_app_com_rotas_de_teste(), Role.ADMIN)

    # Act
    resposta = cliente.get("/rota-de-admin-de-teste")

    # Assert
    assert resposta.status_code == 200


def test_deveria_retornar_403_quando_profissional_chamar_rota_de_admin() -> None:
    # Arrange
    cliente = _como(_app_com_rotas_de_teste(), Role.PROFISSIONAL)

    # Act
    resposta = cliente.get("/rota-de-admin-de-teste")

    # Assert
    assert resposta.status_code == 403


def test_deveria_retornar_403_quando_admin_chamar_rota_clinica() -> None:
    # Arrange
    cliente = _como(_app_com_rotas_de_teste(), Role.ADMIN)

    # Act
    resposta = cliente.get("/rota-clinica-de-teste")

    # Assert
    assert resposta.status_code == 403


def test_deveria_aceitar_profissional_em_rota_clinica() -> None:
    # Arrange
    cliente = _como(_app_com_rotas_de_teste(), Role.PROFISSIONAL)

    # Act
    resposta = cliente.get("/rota-clinica-de-teste")

    # Assert
    assert resposta.status_code == 200


def test_deveria_recusar_a_troca_do_proprio_papel() -> None:
    # Arrange
    app = create_app()
    corpos: list[type[BaseModel]] = [
        parametro.field_info.annotation  # type: ignore[misc]
        for rota in _rotas(app)
        if (rota.path.startswith("/api/v1/auth/") or "/me" in rota.path)
        for parametro in rota.dependant.body_params
    ]

    # Act
    com_papel = [corpo.__name__ for corpo in corpos if "role" in corpo.model_fields]

    # Assert
    assert corpos
    assert com_papel == []


@pytest.mark.parametrize("role", [Role.ADMIN, Role.PROFISSIONAL])
def test_deveria_expor_apenas_os_dois_papeis_do_sistema(role: Role) -> None:
    # Arrange / Act
    papeis = {r.value for r in Role}

    # Assert
    assert papeis == {"admin", "profissional"}
    assert role.value in papeis


def test_deveria_ligar_o_profissional_ao_banco_em_toda_rota_de_pacientes() -> None:
    # Arrange
    from app.modules.patients.routers.patients import get_patient_service

    app = create_app()

    # Act
    sem_contexto = [
        rota.path
        for rota in _rotas(app)
        if rota.path.startswith("/api/v1/patients")
        and get_patient_service not in _dependencias(rota.dependant)
    ]

    # Assert
    assert any(r.path.startswith("/api/v1/patients") for r in _rotas(app))
    assert sem_contexto == []


def test_deveria_ligar_o_profissional_ao_banco_em_toda_rota_da_credencial_de_ia() -> None:
    # Arrange
    from app.modules.identity.routers.ai_credentials import get_ai_credential_service

    app = create_app()

    # Act
    sem_contexto = [
        rota.path
        for rota in _rotas(app)
        if rota.path.startswith("/api/v1/ai-credential")
        and get_ai_credential_service not in _dependencias(rota.dependant)
    ]

    # Assert
    assert any(r.path.startswith("/api/v1/ai-credential") for r in _rotas(app))
    assert sem_contexto == []


def test_deveria_ligar_o_profissional_ao_banco_em_toda_rota_de_tarefas() -> None:
    # Arrange
    from app.shared.jobs.router import get_job_service

    app = create_app()

    # Act
    sem_contexto = [
        rota.path
        for rota in _rotas(app)
        if rota.path.startswith("/api/v1/jobs")
        and get_job_service not in _dependencias(rota.dependant)
    ]

    # Assert
    assert any(r.path.startswith("/api/v1/jobs") for r in _rotas(app))
    assert sem_contexto == []


def test_deveria_ligar_o_profissional_ao_banco_em_toda_rota_de_modelos() -> None:
    # Arrange
    from app.modules.templates.routers.template_assets import get_template_asset_service
    from app.modules.templates.routers.templates import get_template_service

    app = create_app()
    aceitos = {get_template_service, get_template_asset_service}

    # Act
    sem_contexto = [
        rota.path
        for rota in _rotas(app)
        if rota.path.startswith("/api/v1/templates")
        and not aceitos & set(_dependencias(rota.dependant))
    ]

    # Assert
    assert any(r.path.startswith("/api/v1/templates") for r in _rotas(app))
    assert sem_contexto == []


def test_deveria_ligar_o_profissional_ao_banco_em_toda_rota_do_drive_menos_o_callback() -> None:
    # Arrange
    from app.modules.integrations.routers.google_drive import (
        get_drive_connection_service,
        get_drive_file_service,
    )

    app = create_app()
    prefixo = "/api/v1/integrations/google-drive"

    # Act
    sem_contexto = [
        rota.path
        for rota in _rotas(app)
        if rota.path.startswith(prefixo)
        and rota.path != CALLBACK_DO_DRIVE
        and get_drive_connection_service not in _dependencias(rota.dependant)
        and get_drive_file_service not in _dependencias(rota.dependant)
    ]

    # Assert
    assert any(r.path.startswith(prefixo) for r in _rotas(app))
    assert sem_contexto == []


def test_deveria_ligar_o_profissional_ao_banco_em_toda_rota_de_laudos() -> None:
    # Arrange
    from app.modules.reports.routers.reports import get_report_service

    app = create_app()

    # Act
    sem_contexto = [
        rota.path
        for rota in _rotas(app)
        if rota.path.startswith("/api/v1/reports")
        and get_report_service not in _dependencias(rota.dependant)
    ]

    # Assert
    assert any(r.path.startswith("/api/v1/reports") for r in _rotas(app))
    assert sem_contexto == []


def test_deveria_cobrir_a_rota_de_exportacao_na_varredura_de_laudos() -> None:
    # Arrange
    from app.modules.reports.routers.reports import get_report_service

    app = create_app()

    # Act
    exportacao = [
        rota
        for rota in _rotas(app)
        if rota.path == "/api/v1/reports/{report_id}/export" and "GET" in rota.methods
    ]

    # Assert
    assert len(exportacao) == 1
    assert get_report_service in _dependencias(exportacao[0].dependant)
