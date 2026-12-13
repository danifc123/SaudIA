import json
import logging
import uuid
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

from app.modules.identity.services.ai_credential_service import AICredentialService
from app.modules.templates.models import Template
from app.modules.templates.services.import_job import make_import_handler
from app.modules.templates.services.template_service import TemplateService
from app.shared.crypto import encrypt_bytes
from app.shared.jobs.errors import RetryableJobError
from app.shared.jobs.models import Job
from app.shared.rls import bind_current_user
from tests.support.clock import RelogioFalso
from tests.support.pdfs import gerar_pdf

CHAVE = Fernet.generate_key().decode()
TEXTO_RECONHECIVEL = "texto-ficticio-reconhecivel-da-ia"
CriarDono = Callable[[], uuid.UUID]
ESTRUTURA = {
    "schema_version": 1,
    "blocks": [{"type": "text", "id": "t", "text": "{{campo}}"}],
    "fields": [{"id": "campo", "label": "Campo", "kind": "variable", "instruction": "Preencher"}],
}


class Provedor:
    """Provedor HTTP simulado: `status` e `texto` definem a resposta; guarda os pedidos."""

    def __init__(self) -> None:
        self.status = 200
        self.texto = json.dumps(ESTRUTURA)
        self.pedidos: list[dict[str, Any]] = []

    def __call__(self, requisicao: httpx.Request) -> httpx.Response:
        self.pedidos.append(json.loads(requisicao.content))
        if self.status != 200:
            return httpx.Response(self.status, json={"erro": TEXTO_RECONHECIVEL})
        return httpx.Response(200, json={"choices": [{"message": {"content": self.texto}}]})


@pytest.fixture
def provedor() -> Provedor:
    return Provedor()


@pytest.fixture
def preparar(
    sessao_da_aplicacao: Session, criar_dono: CriarDono, relogio: RelogioFalso, provedor: Provedor
) -> Callable[[], tuple[Template, Job, Callable[..., Any]]]:
    """Cria um modelo "importando" com credencial e devolve (modelo, tarefa, executor)."""

    def montar() -> tuple[Template, Job, Callable[..., Any]]:
        dono = criar_dono()
        bind_current_user(sessao_da_aplicacao, dono)
        cliente = httpx.Client(transport=httpx.MockTransport(provedor))
        credenciais = AICredentialService(sessao_da_aplicacao, dono, CHAVE, http_client=cliente)
        credenciais.save("openai_compatible", "m", "chave-ficticia", "http://localhost:11434/v1")
        modelo = TemplateService(sessao_da_aplicacao, dono, CHAVE, credenciais, relogio).create(
            "Avaliação", gerar_pdf(2), declaration=True
        )
        tarefa = sessao_da_aplicacao.get(Job, modelo.import_job_id)
        assert tarefa is not None
        tarefa.attempts = 1
        executor = make_import_handler(CHAVE, allow_fake=False, http_client=cliente)
        return modelo, tarefa, executor

    return montar


def test_deveria_gravar_a_estrutura_e_passar_para_revisao_quando_a_ia_responde_certo(
    sessao_da_aplicacao: Session,
    preparar: Callable[[], tuple[Template, Job, Callable[..., Any]]],
    provedor: Provedor,
) -> None:
    # Arrange
    modelo, tarefa, executor = preparar()

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert modelo.status == "review" and modelo.error_code is None
    assert modelo.content is not None and modelo.content["fields"][0]["id"] == "campo"
    assert resultado == {"status": "review"}
    anexos = json.dumps(provedor.pedidos[0]).count('"type": "image_url"')
    assert anexos == 2  # uma imagem por página


@pytest.mark.parametrize(
    ("status", "codigo"),
    [(401, "ai_invalid_key"), (400, "ai_invalid_response")],
)
def test_deveria_marcar_falha_com_o_codigo_sem_levantar_quando_o_erro_e_permanente(
    sessao_da_aplicacao: Session,
    preparar: Callable[[], tuple[Template, Job, Callable[..., Any]]],
    provedor: Provedor,
    status: int,
    codigo: str,
) -> None:
    # Arrange
    modelo, tarefa, executor = preparar()
    provedor.status = status

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert (modelo.status, modelo.error_code) == ("failed", codigo)
    assert resultado == {"status": "failed", "error": codigo}


def test_deveria_levantar_erro_repetivel_com_tentativas_sobrando_sem_alterar_o_modelo(
    sessao_da_aplicacao: Session,
    preparar: Callable[[], tuple[Template, Job, Callable[..., Any]]],
    provedor: Provedor,
) -> None:
    # Arrange
    modelo, tarefa, executor = preparar()
    provedor.status = 429

    # Act
    with pytest.raises(RetryableJobError) as erro:
        executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert erro.value.code == "ai_rate_limit" and modelo.status == "importing"


def test_deveria_marcar_falha_na_ultima_tentativa_de_um_erro_repetivel(
    sessao_da_aplicacao: Session,
    preparar: Callable[[], tuple[Template, Job, Callable[..., Any]]],
    provedor: Provedor,
) -> None:
    # Arrange
    modelo, tarefa, executor = preparar()
    provedor.status = 503
    tarefa.attempts = tarefa.max_attempts

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert (modelo.status, modelo.error_code) == ("failed", "ai_unavailable")
    assert resultado == {"status": "failed", "error": "ai_unavailable"}


def test_deveria_tratar_estrutura_invalida_da_ia_como_resposta_invalida_repetivel(
    sessao_da_aplicacao: Session,
    preparar: Callable[[], tuple[Template, Job, Callable[..., Any]]],
    provedor: Provedor,
) -> None:
    # Arrange
    modelo, tarefa, executor = preparar()
    provedor.texto = json.dumps({"schema_version": 1, "blocks": "errado"})

    # Act
    with pytest.raises(RetryableJobError) as erro:
        executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert erro.value.code == "ai_invalid_response" and modelo.status == "importing"


def test_deveria_marcar_falha_de_pdf_ilegivel_sem_chamar_a_ia(
    sessao_da_aplicacao: Session,
    preparar: Callable[[], tuple[Template, Job, Callable[..., Any]]],
    provedor: Provedor,
) -> None:
    # Arrange
    modelo, tarefa, executor = preparar()

    modelo.original_encrypted = encrypt_bytes(b"%PDF-1.4\ncorrompido", CHAVE)

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert (modelo.status, modelo.error_code) == ("failed", "pdf_unreadable")
    assert resultado == {"status": "failed", "error": "pdf_unreadable"}
    assert provedor.pedidos == []


def test_deveria_ignorar_a_tarefa_quando_o_modelo_nao_esta_mais_importando(
    sessao_da_aplicacao: Session,
    preparar: Callable[[], tuple[Template, Job, Callable[..., Any]]],
    provedor: Provedor,
) -> None:
    # Arrange
    modelo, tarefa, executor = preparar()
    sessao_da_aplicacao.delete(modelo)
    sessao_da_aplicacao.flush()

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert resultado == {"status": "skipped"}
    assert provedor.pedidos == []


def test_deveria_nao_registrar_em_log_o_conteudo_da_ia_nem_o_nome_do_modelo(
    sessao_da_aplicacao: Session,
    preparar: Callable[[], tuple[Template, Job, Callable[..., Any]]],
    provedor: Provedor,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    caplog.set_level(logging.DEBUG)
    modelo, tarefa, executor = preparar()
    provedor.texto = json.dumps(
        {
            **ESTRUTURA,
            "blocks": [{"type": "text", "id": "t", "text": TEXTO_RECONHECIVEL + "{{campo}}"}],
        }
    )

    # Act
    executor(sessao_da_aplicacao, tarefa)
    modelo.status = "importing"
    provedor.status = 401
    executor(sessao_da_aplicacao, tarefa)

    # Assert
    logs = " ".join(r.getMessage() for r in caplog.records if r.name == "saudia.templates")
    assert "template_import" in logs
    assert TEXTO_RECONHECIVEL not in logs and "Avaliação" not in logs


@pytest.mark.parametrize("payload", [{}, {"template_id": "isto-nao-e-uuid"}])
def test_deveria_pular_a_tarefa_sem_levantar_quando_o_payload_esta_malformado(
    sessao_da_aplicacao: Session,
    preparar: Callable[[], tuple[Template, Job, Callable[..., Any]]],
    payload: dict[str, Any],
) -> None:
    # Arrange
    modelo, tarefa, executor = preparar()
    tarefa.payload = payload

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert resultado == {"status": "skipped"} and modelo.status == "importing"
