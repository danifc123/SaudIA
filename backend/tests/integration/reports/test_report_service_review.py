import logging
import uuid
from collections.abc import Callable

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.reports.services.report_content import load_content
from app.modules.reports.services.report_service import (
    InvalidReportStateError,
    InvalidValuesError,
    ReportNotFoundError,
)
from tests.integration.reports.cenario import CHAVE, Cenario
from tests.support.clock import RelogioFalso

CriarDono = Callable[[], uuid.UUID]
RECONHECIVEL = "Texto reconhecivel do rascunho"


@pytest.fixture
def cenario(sessao_da_aplicacao: Session, relogio: RelogioFalso, criar_dono: CriarDono) -> Cenario:
    return Cenario(sessao_da_aplicacao, relogio, criar_dono()).com_credencial()


# region Consulta


def test_deveria_listar_so_os_rascunhos_sem_trazer_o_conteudo(cenario: Cenario) -> None:
    # Arrange
    rascunho = cenario.rascunho()
    cenario.rascunho(estado="approved")
    cenario.criar()

    # Act
    listados = cenario.servico.list_reports(status="draft", patient_id=None, limit=10, offset=0)

    # Assert
    assert [laudo.id for laudo in listados] == [rascunho.id]


def test_deveria_filtrar_por_paciente_e_paginar_a_listagem(cenario: Cenario) -> None:
    # Arrange
    cenario.rascunho()
    cenario.rascunho()
    outro = cenario.pacientes.create("Outra Pessoa", None, None)

    # Act
    do_paciente = cenario.servico.list_reports(
        status=None, patient_id=cenario.paciente.id, limit=1, offset=0
    )
    do_outro = cenario.servico.list_reports(status=None, patient_id=outro.id, limit=10, offset=0)

    # Assert
    assert len(do_paciente) == 1 and do_outro == []


def test_deveria_consultar_o_rascunho_com_estrutura_valores_e_trilha_dos_arquivos(
    cenario: Cenario,
) -> None:
    # Arrange
    rascunho = cenario.rascunho()

    # Act
    laudo, conteudo = cenario.servico.get_with_content(rascunho.id)

    # Assert
    assert laudo.status == "draft"
    assert conteudo.values["avaliacao"] == RECONHECIVEL and conteudo.values["observacao"] is None
    assert [f.used for f in conteudo.files] == [True, True]
    assert [campo.id for campo in conteudo.structure.fields][0] == "avaliacao"


def test_deveria_manter_o_laudo_consultavel_com_a_estrutura_depois_de_excluir_o_modelo(
    cenario: Cenario,
) -> None:
    # Arrange
    rascunho = cenario.rascunho()
    campos_antes = [campo.id for campo in load_content(rascunho, CHAVE).structure.fields]

    # Act
    cenario.modelos.delete(cenario.modelo.id)
    cenario.sessao.expire_all()
    laudo, conteudo = cenario.servico.get_with_content(rascunho.id)

    # Assert
    assert laudo.template_id is None
    assert [campo.id for campo in conteudo.structure.fields] == campos_antes
    assert conteudo.values["avaliacao"] == RECONHECIVEL


def test_deveria_tratar_laudo_inexistente_como_nao_encontrado(cenario: Cenario) -> None:
    # Act e Assert
    with pytest.raises(ReportNotFoundError):
        cenario.servico.get_with_content(uuid.uuid4())


# endregion

# region Edição


def test_deveria_gravar_o_novo_valor_e_manter_o_rascunho(cenario: Cenario) -> None:
    # Arrange
    rascunho = cenario.rascunho()

    # Act
    laudo, conteudo = cenario.servico.update_values(
        rascunho.id, {"avaliacao": "  Novo texto ", "nascimento": "2015-03-10"}
    )

    # Assert
    assert laudo.status == "draft"
    assert conteudo.values["avaliacao"] == "Novo texto"
    assert conteudo.values["nascimento"] == "10/03/2015"
    assert load_content(laudo, CHAVE).values["avaliacao"] == "Novo texto"


def test_deveria_deixar_o_campo_em_branco_quando_o_valor_enviado_for_vazio(
    cenario: Cenario,
) -> None:
    # Arrange
    rascunho = cenario.rascunho()

    # Act
    _, conteudo = cenario.servico.update_values(rascunho.id, {"avaliacao": "   "})

    # Assert
    assert conteudo.values["avaliacao"] is None


@pytest.mark.parametrize(
    "valores",
    [
        {"nascimento": "ontem"},
        {"clinica": "Outro nome"},
        {"campo_inexistente": "x"},
        {"avaliacao": "x" * 5001},
    ],
)
def test_deveria_recusar_valor_invalido_campo_fixo_ou_desconhecido_sem_mudar_nada(
    cenario: Cenario, valores: dict[str, str | None]
) -> None:
    # Arrange
    rascunho = cenario.rascunho()

    # Act e Assert
    with pytest.raises(InvalidValuesError):
        cenario.servico.update_values(rascunho.id, {"avaliacao": "Mudou", **valores})
    assert load_content(rascunho, CHAVE).values["avaliacao"] == RECONHECIVEL


def test_deveria_voltar_o_laudo_aprovado_para_rascunho_ao_editar(
    cenario: Cenario, relogio: RelogioFalso
) -> None:
    # Arrange
    laudo = cenario.rascunho(estado="approved")
    laudo.approved_at = relogio()

    # Act
    editado, _ = cenario.servico.update_values(laudo.id, {"avaliacao": "Corrigido"})

    # Assert
    assert (editado.status, editado.approved_at) == ("draft", None)


@pytest.mark.parametrize("estado", ["generating", "failed"])
def test_deveria_recusar_edicao_de_laudo_gerando_ou_falho(cenario: Cenario, estado: str) -> None:
    # Arrange
    laudo = cenario.rascunho(estado=estado)

    # Act e Assert
    with pytest.raises(InvalidReportStateError):
        cenario.servico.update_values(laudo.id, {"avaliacao": "x"})


# endregion

# region Aprovação, repetição e exclusão


def test_deveria_aprovar_o_rascunho_registrando_a_data(
    cenario: Cenario, relogio: RelogioFalso
) -> None:
    # Arrange
    rascunho = cenario.rascunho()

    # Act
    aprovado = cenario.servico.approve(rascunho.id)

    # Assert
    assert (aprovado.status, aprovado.approved_at) == ("approved", relogio())


@pytest.mark.parametrize("estado", ["generating", "failed", "approved"])
def test_deveria_recusar_aprovar_o_que_nao_e_rascunho(cenario: Cenario, estado: str) -> None:
    # Arrange
    laudo = cenario.rascunho(estado=estado)

    # Act e Assert
    with pytest.raises(InvalidReportStateError):
        cenario.servico.approve(laudo.id)
    assert laudo.status == estado


def test_deveria_repetir_o_laudo_falho_com_nova_tarefa_e_trilha_limpa(cenario: Cenario) -> None:
    # Arrange
    falho = cenario.rascunho(estado="failed")
    falho.error_code = "ai_unavailable"
    tarefa_antiga = falho.generate_job_id

    # Act
    laudo = cenario.servico.retry(falho.id)

    # Assert
    tarefas: int = cenario.sessao.execute(
        text("SELECT count(*) FROM jobs WHERE type = 'report.generate'")
    ).scalar_one()
    assert (laudo.status, laudo.error_code) == ("generating", None)
    assert laudo.generate_job_id != tarefa_antiga and tarefas == 2
    assert [f.used for f in load_content(laudo, CHAVE).files] == [None, None]


@pytest.mark.parametrize("estado", ["generating", "draft", "approved"])
def test_deveria_recusar_repetir_o_que_nao_esta_falho(cenario: Cenario, estado: str) -> None:
    # Arrange
    laudo = cenario.rascunho(estado=estado)

    # Act e Assert
    with pytest.raises(InvalidReportStateError):
        cenario.servico.retry(laudo.id)


@pytest.mark.parametrize("estado", ["generating", "draft", "approved", "failed"])
def test_deveria_excluir_o_laudo_em_qualquer_estado(cenario: Cenario, estado: str) -> None:
    # Arrange
    laudo = cenario.rascunho(estado=estado)

    # Act
    cenario.servico.delete(laudo.id)

    # Assert
    with pytest.raises(ReportNotFoundError):
        cenario.servico.get_with_content(laudo.id)


def test_deveria_tratar_laudo_de_outro_dono_como_inexistente_em_toda_operacao(
    cenario: Cenario, sessao_da_aplicacao: Session, relogio: RelogioFalso, criar_dono: CriarDono
) -> None:
    # Arrange
    laudo = cenario.rascunho()
    outro = Cenario(sessao_da_aplicacao, relogio, criar_dono()).com_credencial()
    operacoes: list[Callable[[], object]] = [
        lambda: outro.servico.get_with_content(laudo.id),
        lambda: outro.servico.update_values(laudo.id, {"avaliacao": "x"}),
        lambda: outro.servico.approve(laudo.id),
        lambda: outro.servico.retry(laudo.id),
        lambda: outro.servico.delete(laudo.id),
    ]

    # Act e Assert
    for operacao in operacoes:
        with pytest.raises(ReportNotFoundError):
            operacao()


def test_deveria_nao_gravar_valores_de_campos_em_log_na_edicao_aprovacao_e_exclusao(
    cenario: Cenario, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    rascunho = cenario.rascunho()

    # Act
    with caplog.at_level(logging.DEBUG):
        cenario.servico.update_values(rascunho.id, {"avaliacao": "Valor-reconhecivel-editado"})
        cenario.servico.approve(rascunho.id)
        cenario.servico.delete(rascunho.id)

    # Assert
    registrado = " ".join(r.getMessage() for r in caplog.records)
    for sensivel in ("Valor-reconhecivel", RECONHECIVEL, "Maria", "Relatorio"):
        assert sensivel not in registrado
    assert "event=report_approved" in registrado


# endregion
