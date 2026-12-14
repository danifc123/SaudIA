import logging
import uuid
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.modules.integrations.models import DriveConnection, DriveFile
from app.modules.integrations.services.drive_connection_service import DriveConnectionService
from app.modules.integrations.services.google_drive_client import (
    GoogleDriveClient,
    GoogleOAuthConfig,
)
from app.modules.integrations.services.sync_job import make_sync_handler
from app.modules.patients.services.patient_service import PatientService
from app.shared.crypto import encrypt
from app.shared.jobs.errors import RetryableJobError
from app.shared.jobs.models import Job
from app.shared.rls import bind_current_user
from tests.support.clock import RelogioFalso

CriarDono = Callable[[], uuid.UUID]
Montar = Callable[[], tuple[uuid.UUID, Job, Callable[..., Any]]]
TOKEN_ATUALIZACAO = "token-atualizacao-ficticio-reconhecivel"
NOME_RECONHECIVEL = "Fulano Ficticio Reconhecivel"
ARQUIVO_RECONHECIVEL = f"{NOME_RECONHECIVEL} - 0123.pdf"


class Google:
    """Google simulado: a renovação do token responde sempre; a listagem é configurável."""

    def __init__(self) -> None:
        self.paginas: list[dict[str, Any]] = [{"files": []}]
        self.status_listagem = 200
        self.corpo_listagem: dict[str, Any] = {}
        self.pedidos: list[httpx.Request] = []

    def __call__(self, requisicao: httpx.Request) -> httpx.Response:
        self.pedidos.append(requisicao)
        if requisicao.url.host == "oauth2.googleapis.com":
            if self.status_listagem == 400:
                return httpx.Response(400, json={"error": "invalid_grant"})
            return httpx.Response(200, json={"access_token": "acesso-ficticio"})
        if self.status_listagem != 200:
            return httpx.Response(self.status_listagem, json=self.corpo_listagem)
        pagina = int(requisicao.url.params.get("pageToken", "0"))
        return httpx.Response(200, json=self.paginas[pagina])


def _pdf(drive_id: str, nome: str) -> dict[str, Any]:
    return {
        "id": drive_id,
        "name": nome,
        "size": "1000",
        "modifiedTime": "2026-12-13T10:00:00.000Z",
    }


@pytest.fixture
def google() -> Google:
    return Google()


@pytest.fixture
def montar(
    sessao_da_aplicacao: Session,
    criar_dono: CriarDono,
    settings_drive: Settings,
    relogio: RelogioFalso,
    google: Google,
) -> Montar:
    """Cria um dono conectado, com pasta escolhida, e devolve (dono, tarefa, executor)."""

    def criar() -> tuple[uuid.UUID, Job, Callable[..., Any]]:
        dono = criar_dono()
        bind_current_user(sessao_da_aplicacao, dono)
        sessao_da_aplicacao.add(
            DriveConnection(
                owner_id=dono,
                status="connected",
                encrypted_refresh_token=encrypt(TOKEN_ATUALIZACAO, settings_drive.encryption_key),
                folder_id="pasta-1",
                folder_name="Pacientes",
            )
        )
        sessao_da_aplicacao.flush()
        cliente = GoogleDriveClient(
            GoogleOAuthConfig("id-ficticio", "segredo-google", "http://localhost/cb"),
            http_client=httpx.Client(transport=httpx.MockTransport(google)),
        )
        servico = DriveConnectionService(
            sessao_da_aplicacao, dono, settings_drive, client=cliente, now=relogio
        )
        tarefa = sessao_da_aplicacao.get(Job, servico.request_sync())
        assert tarefa is not None
        tarefa.attempts = 1
        executor = make_sync_handler(settings_drive, client=cliente, now=relogio)
        return dono, tarefa, executor

    return criar


def _conexao(sessao: Session) -> DriveConnection:
    return sessao.execute(select(DriveConnection)).scalar_one()


def _nomes(sessao: Session) -> set[str]:
    return {f.name for f in sessao.execute(select(DriveFile)).scalars()}


def test_deveria_gravar_o_indice_e_o_estado_da_sincronizacao_quando_o_google_responde(
    sessao_da_aplicacao: Session, montar: Montar, google: Google, relogio: RelogioFalso
) -> None:
    # Arrange
    dono, tarefa, executor = montar()
    PatientService(sessao_da_aplicacao, dono).create(NOME_RECONHECIVEL, "0123", None)
    google.paginas = [
        {"files": [_pdf("a", ARQUIVO_RECONHECIVEL), _pdf("b", "Documento solto.pdf")]}
    ]

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    conexao = _conexao(sessao_da_aplicacao)
    arquivos = {f.name: f for f in sessao_da_aplicacao.execute(select(DriveFile)).scalars()}
    assert resultado == {
        "status": "ok",
        "added": 2,
        "removed": 0,
        "identified": 1,
        "unidentified": 1,
    }
    assert conexao.last_sync_status == "ok" and conexao.last_error_code is None
    assert conexao.last_sync_at == relogio()
    assert set(arquivos) == {ARQUIVO_RECONHECIVEL, "Documento solto.pdf"}
    assert arquivos[ARQUIVO_RECONHECIVEL].patient_id is not None
    assert arquivos["Documento solto.pdf"].unidentified_reason == "patient_not_found"


def test_deveria_ler_todas_as_paginas_antes_de_gravar_o_indice(
    sessao_da_aplicacao: Session, montar: Montar, google: Google
) -> None:
    # Arrange
    _, tarefa, executor = montar()
    google.paginas = [
        {"files": [_pdf("a", "Um.pdf")], "nextPageToken": "1"},
        {"files": [_pdf("b", "Dois.pdf")]},
    ]

    # Act
    executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert _nomes(sessao_da_aplicacao) == {"Um.pdf", "Dois.pdf"}


def test_deveria_levantar_erro_repetivel_com_tentativas_sobrando_sem_gravar_nada(
    sessao_da_aplicacao: Session, montar: Montar, google: Google
) -> None:
    # Arrange
    _, tarefa, executor = montar()
    google.status_listagem = 503

    # Act
    with pytest.raises(RetryableJobError) as erro:
        executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert erro.value.code == "drive_unavailable"
    assert _conexao(sessao_da_aplicacao).last_sync_status is None
    assert _nomes(sessao_da_aplicacao) == set()


def test_deveria_marcar_falha_na_ultima_tentativa_de_um_erro_repetivel(
    sessao_da_aplicacao: Session, montar: Montar, google: Google
) -> None:
    # Arrange
    _, tarefa, executor = montar()
    tarefa.attempts = tarefa.max_attempts
    google.status_listagem = 503

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    conexao = _conexao(sessao_da_aplicacao)
    assert resultado == {"status": "failed", "error": "drive_unavailable"}
    assert (conexao.last_sync_status, conexao.last_error_code) == ("failed", "drive_unavailable")
    assert conexao.status == "connected"


def test_deveria_marcar_precisa_reconectar_quando_o_google_recusa_o_token(
    sessao_da_aplicacao: Session, montar: Montar, google: Google
) -> None:
    # Arrange
    _, tarefa, executor = montar()
    google.status_listagem = 400

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    conexao = _conexao(sessao_da_aplicacao)
    assert resultado == {"status": "failed", "error": "drive_authorization_revoked"}
    assert conexao.status == "needs_reconnect"
    assert conexao.last_error_code == "drive_authorization_revoked"


def test_deveria_marcar_pasta_nao_encontrada_quando_o_google_responde_404(
    sessao_da_aplicacao: Session, montar: Montar, google: Google
) -> None:
    # Arrange
    _, tarefa, executor = montar()
    google.status_listagem = 404

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    conexao = _conexao(sessao_da_aplicacao)
    assert resultado == {"status": "failed", "error": "drive_folder_not_found"}
    assert (conexao.last_sync_status, conexao.status) == ("failed", "connected")


def test_deveria_manter_o_indice_anterior_quando_a_pasta_passa_do_limite(
    sessao_da_aplicacao: Session,
    montar: Montar,
    google: Google,
    settings_drive: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    _, tarefa, executor = montar()
    google.paginas = [{"files": [_pdf("a", "Antigo.pdf")]}]
    executor(sessao_da_aplicacao, tarefa)
    monkeypatch.setattr("app.modules.integrations.services.sync_job.MAX_FILES", 1)
    google.paginas = [{"files": [_pdf("a", "Antigo.pdf"), _pdf("b", "Novo.pdf")]}]

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert resultado == {"status": "failed", "error": "drive_folder_too_large"}
    assert _nomes(sessao_da_aplicacao) == {"Antigo.pdf"}


def test_deveria_ignorar_a_tarefa_quando_a_conexao_foi_removida(
    sessao_da_aplicacao: Session, montar: Montar
) -> None:
    # Arrange
    _, tarefa, executor = montar()
    sessao_da_aplicacao.delete(_conexao(sessao_da_aplicacao))
    sessao_da_aplicacao.flush()

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert resultado == {"status": "skipped"}


def test_deveria_ignorar_a_tarefa_quando_a_conexao_precisa_reconectar(
    sessao_da_aplicacao: Session, montar: Montar, google: Google
) -> None:
    # Arrange
    _, tarefa, executor = montar()
    _conexao(sessao_da_aplicacao).status = "needs_reconnect"
    sessao_da_aplicacao.flush()

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert resultado == {"status": "skipped"}
    assert google.pedidos == []


def test_deveria_nao_registrar_em_log_nomes_de_arquivos_pacientes_nem_tokens(
    sessao_da_aplicacao: Session,
    montar: Montar,
    google: Google,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    caplog.set_level(logging.DEBUG)
    dono, tarefa, executor = montar()
    PatientService(sessao_da_aplicacao, dono).create(NOME_RECONHECIVEL, "0123", None)
    google.paginas = [{"files": [_pdf("a", ARQUIVO_RECONHECIVEL)]}]

    # Act
    executor(sessao_da_aplicacao, tarefa)  # sucesso
    google.status_listagem = 400  # depois, falha
    executor(sessao_da_aplicacao, tarefa)

    # Assert
    texto = caplog.text
    for sigiloso in (NOME_RECONHECIVEL, "Ficticio", TOKEN_ATUALIZACAO, "acesso-ficticio"):
        assert sigiloso not in texto
    assert "saudia.integrations" in texto
