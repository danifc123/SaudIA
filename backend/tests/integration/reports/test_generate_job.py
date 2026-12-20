import json
import logging
from collections.abc import Callable

import pytest
from sqlalchemy.orm import Session

from app.modules.patients.services.patient_service import PatientNotFoundError, PatientService
from app.shared.jobs.errors import RetryableJobError
from tests.integration.reports.cenario import Cenario
from tests.integration.reports.geracao import Geracao, Google, Provedor
from tests.support.clock import RelogioFalso
from tests.support.pdfs import gerar_pdf_com_texto, gerar_pdf_escaneado

CriarDono = Callable[[], object]
TEXTO = (
    "Maria Exemplo Silva (ficha 0123), nascida em 09/03/2015, participou da sessão. "
    "Maria manteve a atenção na atividade. Contato da mãe: (11) 98765-4321."
)
RESPOSTA = json.dumps(
    {
        "avaliacao": "[PACIENTE_1] manteve a atenção.",
        "nascimento": "[NASCIMENTO_1]",
        "observacao": None,
        "campo_inventado": "descartado",
    }
)


def _montar(
    sessao: Session,
    relogio: RelogioFalso,
    criar_dono: Callable[[], object],
    *,
    conteudos: dict[str, bytes | int] | None = None,
    resposta: str = RESPOSTA,
    conectado: bool = True,
) -> Geracao:
    cenario = Cenario(sessao, relogio, criar_dono(), com_numero=True)  # type: ignore[arg-type]
    google = Google(
        conteudos or {"d1": gerar_pdf_com_texto([TEXTO]), "d2": gerar_pdf_com_texto([TEXTO])}
    )
    return Geracao(cenario, google, Provedor(resposta), conectado=conectado)


@pytest.fixture
def montar(
    sessao_da_aplicacao: Session, relogio: RelogioFalso, criar_dono: Callable[[], object]
) -> Callable[..., Geracao]:
    def criar(**opcoes: object) -> Geracao:
        return _montar(sessao_da_aplicacao, relogio, criar_dono, **opcoes)  # type: ignore[arg-type]

    return criar


def test_deveria_gravar_o_rascunho_com_valores_restaurados_e_a_trilha_dos_arquivos(
    montar: Callable[..., Geracao],
) -> None:
    # Arrange
    geracao = montar()

    # Act
    resultado = geracao.executar()

    # Assert
    conteudo = geracao.conteudo
    assert resultado == {"status": "draft"}
    assert (geracao.laudo.status, geracao.laudo.error_code) == ("draft", None)
    assert conteudo["values"] == {
        "avaliacao": "Maria Exemplo Silva manteve a atenção.",
        "nascimento": "09/03/2015",
        "observacao": None,
    }
    assert [(f["used"], f["reason"]) for f in conteudo["files"]] == [(True, None), (True, None)]


def test_deveria_enviar_a_ia_so_texto_pseudonimizado_sem_identificador_nem_nome_de_arquivo(
    montar: Callable[..., Geracao],
) -> None:
    # Arrange
    geracao = montar()

    # Act
    geracao.executar()

    # Assert
    assert len(geracao.provedor.corpos) == 1
    enviado = geracao.provedor.corpos[0]
    for proibido in (
        "Maria",
        "Exemplo",
        "Silva",
        "0123",
        "09/03/2015",
        "98765",
        "Relatorio Reconhecivel",
        ".pdf",
        "image_url",
    ):
        assert proibido not in enviado
    for esperado in ("[PACIENTE_1]", "[NASCIMENTO_1]", "[TELEFONE_1]", "DOCUMENTO 2"):
        assert esperado in enviado


def test_deveria_registrar_o_arquivo_escaneado_como_nao_usado_sem_texto(
    montar: Callable[..., Geracao],
) -> None:
    # Arrange
    geracao = montar(conteudos={"d1": gerar_pdf_escaneado(), "d2": gerar_pdf_com_texto([TEXTO])})

    # Act
    geracao.executar()

    # Assert
    assert geracao.laudo.status == "draft"
    assert [(f["used"], f["reason"]) for f in geracao.conteudo["files"]] == [
        (True, None),
        (False, "no_text"),
    ]  # a ordem confirmada é a da lista de ids: "Maria Exemplo Silva.pdf" (d2), depois d1


def test_deveria_nao_gravar_log_com_texto_nome_valor_ou_chave_em_sucesso(
    montar: Callable[..., Geracao], caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    geracao = montar()

    # Act
    with caplog.at_level(logging.DEBUG):
        geracao.executar()

    # Assert
    registrado = " ".join(r.getMessage() for r in caplog.records)
    for sensivel in ("Maria", "Silva", "0123", "atenção", "Relatorio", "chave-ficticia"):
        assert sensivel not in registrado
    assert "event=report_generated" in registrado


@pytest.mark.parametrize("estado", ["draft", "approved", "failed"])
def test_deveria_ignorar_o_laudo_que_nao_esta_gerando(
    montar: Callable[..., Geracao], estado: str
) -> None:
    # Arrange
    geracao = montar()
    geracao.laudo.status = estado

    # Act
    resultado = geracao.executar()

    # Assert
    assert resultado == {"status": "skipped"} and geracao.provedor.corpos == []
    assert geracao.laudo.status == estado


def test_deveria_ignorar_tarefa_de_laudo_ausente(montar: Callable[..., Geracao]) -> None:
    # Arrange
    geracao = montar()
    geracao.tarefa.payload = {"report_id": "00000000-0000-0000-0000-000000000000"}

    # Act
    resultado = geracao.executar()

    # Assert
    assert resultado == {"status": "skipped"}


def test_deveria_repetir_erro_temporario_da_ia_sem_gravar_enquanto_ha_tentativas(
    montar: Callable[..., Geracao],
) -> None:
    # Arrange
    geracao = montar()
    geracao.provedor.status = 503

    # Act e Assert
    with pytest.raises(RetryableJobError):
        geracao.executar()
    assert geracao.laudo.status == "generating" and geracao.laudo.error_code is None


@pytest.mark.parametrize(
    ("status", "codigo"), [(503, "ai_unavailable"), (429, "ai_rate_limit"), (401, "ai_invalid_key")]
)
def test_deveria_falhar_com_o_codigo_na_ultima_tentativa_ou_erro_permanente(
    montar: Callable[..., Geracao], status: int, codigo: str
) -> None:
    # Arrange
    geracao = montar()
    geracao.provedor.status = status
    geracao.tarefa.attempts = geracao.tarefa.max_attempts

    # Act
    resultado = geracao.executar()

    # Assert
    assert resultado == {"status": "failed", "error": codigo}
    assert (geracao.laudo.status, geracao.laudo.error_code) == ("failed", codigo)


def test_deveria_tratar_resposta_que_nao_e_objeto_como_erro_repetivel(
    montar: Callable[..., Geracao],
) -> None:
    # Arrange
    geracao = montar(resposta="[1, 2, 3]")

    # Act e Assert
    with pytest.raises(RetryableJobError):
        geracao.executar()
    geracao.tarefa.attempts = geracao.tarefa.max_attempts
    assert geracao.executar() == {"status": "failed", "error": "ai_invalid_response"}


def test_deveria_falhar_sem_credencial_de_ia_com_o_codigo_credential_missing(
    montar: Callable[..., Geracao],
) -> None:
    # Arrange
    geracao = montar()
    geracao.cenario.credenciais.delete()

    # Act
    resultado = geracao.executar()

    # Assert
    assert resultado == {"status": "failed", "error": "credential_missing"}
    assert geracao.provedor.corpos == []


@pytest.mark.parametrize("cenario_drive", ["desconectado", "revogado"])
def test_deveria_falhar_com_drive_not_connected_quando_o_drive_nao_esta_acessivel(
    montar: Callable[..., Geracao], cenario_drive: str
) -> None:
    # Arrange
    geracao = montar(conectado=cenario_drive != "desconectado")
    if cenario_drive == "revogado":
        geracao.google.token_status = 400

    # Act
    resultado = geracao.executar()

    # Assert
    assert resultado == {"status": "failed", "error": "drive_not_connected"}
    assert geracao.provedor.corpos == []


def test_deveria_falhar_com_patient_not_found_quando_o_paciente_nao_esta_mais_disponivel(
    montar: Callable[..., Geracao], monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    geracao = montar()

    def paciente_ausente(self: PatientService, patient_id: object) -> object:
        raise PatientNotFoundError

    monkeypatch.setattr(PatientService, "get", paciente_ausente)

    # Act
    resultado = geracao.executar()

    # Assert
    assert resultado == {"status": "failed", "error": "patient_not_found"}
    assert geracao.provedor.corpos == []


def test_deveria_falhar_com_no_usable_files_sem_enviar_nada_a_ia_registrando_os_motivos(
    montar: Callable[..., Geracao],
) -> None:
    # Arrange
    geracao = montar(conteudos={"d1": 404, "d2": gerar_pdf_escaneado()})

    # Act
    resultado = geracao.executar()

    # Assert
    assert resultado == {"status": "failed", "error": "no_usable_files"}
    assert geracao.provedor.corpos == []
    assert [f["reason"] for f in geracao.conteudo["files"]] == [
        "no_text",
        "not_found",
    ]  # d2 antes de d1


def test_deveria_falhar_com_pseudonymization_failed_sem_enviar_nada_quando_o_nome_sobra(
    montar: Callable[..., Geracao], monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    geracao = montar()
    monkeypatch.setattr("app.shared.pseudonymization.Pseudonymizer.leaked", lambda self, text: True)

    # Act
    resultado = geracao.executar()

    # Assert
    assert resultado == {"status": "failed", "error": "pseudonymization_failed"}
    assert geracao.provedor.corpos == []


def test_deveria_nao_gravar_log_com_dado_sensivel_em_caso_de_falha(
    montar: Callable[..., Geracao], caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    geracao = montar()
    geracao.provedor.status = 401

    # Act
    with caplog.at_level(logging.DEBUG):
        geracao.executar()

    # Assert
    registrado = " ".join(r.getMessage() for r in caplog.records)
    for sensivel in ("Maria", "Silva", "0123", "Relatorio", "chave-ficticia", "texto-reconhecivel"):
        assert sensivel not in registrado
    assert "code=ai_invalid_key" in registrado
