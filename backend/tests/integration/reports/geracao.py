"""Simuladores e montagem do cenário de geração: Google Drive e provedor de IA fictícios."""

import json
from collections.abc import Callable
from typing import Any

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import Settings
from app.modules.integrations.models import DriveConnection
from app.modules.integrations.services.google_drive_client import (
    GoogleDriveClient,
    GoogleOAuthConfig,
)
from app.modules.reports.models import Report
from app.modules.reports.services.generate_job import make_generate_handler
from app.shared.crypto import decrypt, encrypt
from app.shared.jobs.models import Job
from tests.integration.reports.cenario import CHAVE, Cenario

TEXTO_DA_IA = "texto-reconhecivel-da-ia"


class Google:
    """Google simulado: devolve o conteúdo do arquivo pedido (ou o erro configurado)."""

    def __init__(self, conteudos: dict[str, bytes | int]) -> None:
        self.conteudos = conteudos
        self.token_status = 200
        self.pedidos: list[httpx.Request] = []

    def __call__(self, requisicao: httpx.Request) -> httpx.Response:
        self.pedidos.append(requisicao)
        if requisicao.url.host == "oauth2.googleapis.com":
            if self.token_status != 200:
                return httpx.Response(self.token_status, json={"error": "invalid_grant"})
            return httpx.Response(200, json={"access_token": "acesso-ficticio"})
        conteudo = self.conteudos[requisicao.url.path.rsplit("/", 1)[-1]]
        if isinstance(conteudo, int):
            return httpx.Response(conteudo)
        return httpx.Response(200, content=conteudo)


class Provedor:
    """Provedor de IA simulado: guarda o corpo bruto de cada pedido e responde `texto`."""

    def __init__(self, texto: str) -> None:
        self.texto = texto
        self.status = 200
        self.corpos: list[str] = []

    def __call__(self, requisicao: httpx.Request) -> httpx.Response:
        self.corpos.append(requisicao.content.decode())
        if self.status != 200:
            return httpx.Response(self.status, json={"erro": TEXTO_DA_IA})
        return httpx.Response(200, json={"choices": [{"message": {"content": self.texto}}]})


def settings_de_teste() -> Settings:
    """Configurações fictícias com o app OAuth do Google configurado."""
    return Settings(
        database_url="postgresql+psycopg://ficticio",
        jwt_secret="segredo-jwt-ficticio-apenas-para-testes",
        encryption_key=CHAVE,
        google_client_id="id-ficticio",
        google_client_secret="segredo-google-ficticio",
        google_redirect_uri="http://localhost:8000/api/v1/integrations/google-drive/callback",
        frontend_url="http://frontend.test",
    )


class Geracao:
    """Laudo "gerando" pronto para o executor, com Drive conectado e IA simulados."""

    def __init__(
        self,
        cenario: Cenario,
        google: Google,
        provedor: Provedor,
        *,
        conectado: bool = True,
    ) -> None:
        self.cenario, self.google, self.provedor = cenario, google, provedor
        sessao = cenario.sessao
        if conectado:
            sessao.add(
                DriveConnection(
                    owner_id=cenario.dono,
                    status="connected",
                    encrypted_refresh_token=encrypt("refresh-ficticio", CHAVE),
                    folder_id="pasta-1",
                )
            )
        cenario.credenciais.save(
            "openai_compatible", "m", "chave-ficticia-reconhecivel", "http://localhost:11434/v1"
        )
        self.laudo: Report = cenario.criar()
        tarefa = sessao.get(Job, self.laudo.generate_job_id)
        assert tarefa is not None
        tarefa.attempts = 1
        self.tarefa = tarefa
        drive = GoogleDriveClient(
            GoogleOAuthConfig("id-ficticio", "segredo-google-ficticio", "http://localhost/cb"),
            http_client=httpx.Client(transport=httpx.MockTransport(google)),
        )
        ia = httpx.Client(transport=httpx.MockTransport(provedor))
        self.executor: Callable[[Session, Job], dict[str, object] | None] = make_generate_handler(
            settings_de_teste(), drive_client=drive, ai_http_client=ia
        )

    def executar(self) -> dict[str, object] | None:
        return self.executor(self.cenario.sessao, self.tarefa)

    @property
    def conteudo(self) -> dict[str, Any]:
        """Conteúdo descriptografado do laudo, lido direto do banco."""
        bruto: str = self.cenario.sessao.execute(
            text("SELECT content_encrypted FROM reports WHERE id = :id"), {"id": self.laudo.id}
        ).scalar_one()
        return dict(json.loads(decrypt(bruto, CHAVE)))
