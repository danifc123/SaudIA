import json
import logging
import uuid
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.identity.models import User
from tests.integration.reports.cenario import CHAVE, Cenario
from tests.support.clock import RelogioFalso

URL = "/api/v1/reports"
INEXISTENTE = "00000000-0000-0000-0000-000000000000"
Autenticar = Callable[[User], dict[str, str]]
VALOR_RECONHECIVEL = "Valor-Reconhecivel-Do-Campo"


class Mundo:
    """Profissional autenticado com o cenário de laudos (modelo, paciente e arquivos)."""

    def __init__(self, cenario: Cenario, cabecalho: dict[str, str]) -> None:
        self.cenario, self.cabecalho = cenario, cabecalho

    def pedido(self, **mudancas: Any) -> dict[str, Any]:
        base = {
            "template_id": str(self.cenario.modelo.id),
            "patient_id": str(self.cenario.paciente.id),
            "file_ids": [str(i) for i in self.cenario.ids],
            "files_confirmed": True,
        }
        return base | mudancas


@pytest.fixture
def mundo(
    sessao_http: Session,
    relogio: RelogioFalso,
    criar_usuario: Callable[..., User],
    autenticar: Autenticar,
) -> Mundo:
    usuario = criar_usuario()
    cabecalho = autenticar(usuario)
    return Mundo(Cenario(sessao_http, relogio, usuario.id).com_credencial(), cabecalho)


def _criar(client: TestClient, mundo: Mundo, **mudancas: Any) -> Any:
    return client.post(URL, json=mundo.pedido(**mudancas), headers=mundo.cabecalho)


# region Criação
def test_deveria_responder_202_com_os_ids_e_deixar_o_laudo_gerando(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange e Act
    resposta = _criar(client, mundo)

    # Assert
    corpo = resposta.json()
    consulta = client.get(f"{URL}/{corpo['report_id']}", headers=mundo.cabecalho).json()
    assert resposta.status_code == 202 and corpo["job_id"] and corpo["status"] == "generating"
    assert consulta["status"] == "generating"


@pytest.mark.parametrize(
    "mudanca",
    [
        {"files_confirmed": False},
        {"file_ids": []},
        {"file_ids": [str(uuid.uuid4()) for _ in range(11)]},
    ],
)
def test_deveria_responder_422_sem_confirmacao_ou_com_lista_fora_do_limite(
    client: TestClient, mundo: Mundo, mudanca: dict[str, Any], sessao_http: Session
) -> None:
    # Arrange e Act
    resposta = _criar(client, mundo, **mudanca)

    # Assert
    total: int = sessao_http.execute(text("SELECT count(*) FROM reports")).scalar_one()
    assert resposta.status_code == 422 and total == 0


def test_deveria_responder_422_sem_o_campo_de_confirmacao(client: TestClient, mundo: Mundo) -> None:
    # Arrange
    pedido = mundo.pedido()
    del pedido["files_confirmed"]

    # Act
    resposta = client.post(URL, json=pedido, headers=mundo.cabecalho)

    # Assert
    assert resposta.status_code == 422


def test_deveria_responder_404_para_modelo_ou_paciente_inexistente(
    client: TestClient, mundo: Mundo
) -> None:
    # Act
    sem_modelo = _criar(client, mundo, template_id=INEXISTENTE)
    sem_paciente = _criar(client, mundo, patient_id=INEXISTENTE)

    # Assert
    assert (sem_modelo.status_code, sem_paciente.status_code) == (404, 404)


def test_deveria_responder_409_para_modelo_nao_confirmado(
    client: TestClient, mundo: Mundo, sessao_http: Session
) -> None:
    # Arrange
    mundo.cenario.modelo.status = "review"
    sessao_http.flush()

    # Act
    resposta = _criar(client, mundo)

    # Assert
    assert resposta.status_code == 409


def test_deveria_responder_422_para_arquivo_de_outro_paciente_ou_inexistente(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange
    outro = mundo.cenario.pacientes.create("Outra Pessoa", None, None)

    # Act
    de_outro = _criar(client, mundo, patient_id=str(outro.id))
    inexistente = _criar(client, mundo, file_ids=[INEXISTENTE])

    # Assert
    assert (de_outro.status_code, inexistente.status_code) == (422, 422)


def test_deveria_responder_409_sem_credencial_de_ia(client: TestClient, mundo: Mundo) -> None:
    # Arrange
    mundo.cenario.credenciais.delete()

    # Act
    resposta = _criar(client, mundo)

    # Assert
    assert resposta.status_code == 409


# endregion


# region Consulta
def test_deveria_listar_sem_conteudo_e_filtrar_por_estado_e_paciente(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange
    rascunho = mundo.cenario.rascunho()
    mundo.cenario.criar()

    # Act
    todos = client.get(URL, headers=mundo.cabecalho)
    so_rascunhos = client.get(f"{URL}?status=draft", headers=mundo.cabecalho)
    de_outro_paciente = client.get(f"{URL}?patient_id={INEXISTENTE}", headers=mundo.cabecalho)

    # Assert
    assert len(todos.json()) == 2
    assert [r["id"] for r in so_rascunhos.json()] == [str(rascunho.id)]
    assert de_outro_paciente.json() == []
    for item in todos.json():
        assert not {"values", "structure", "files", "content_encrypted"} & set(item)


def test_deveria_consultar_o_rascunho_com_valores_campos_em_branco_e_trilha(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange
    rascunho = mundo.cenario.rascunho()

    # Act
    resposta = client.get(f"{URL}/{rascunho.id}", headers=mundo.cabecalho)

    # Assert
    corpo = resposta.json()
    assert resposta.status_code == 200 and corpo["status"] == "draft"
    assert corpo["values"]["avaliacao"] == "Texto reconhecivel do rascunho"
    assert corpo["blank_fields"] == ["observacao"]
    assert [f["used"] for f in corpo["files"]] == [True, True]
    assert corpo["structure"]["fields"][0]["id"] == "avaliacao"


def test_deveria_nunca_expor_o_conteudo_cifrado_nem_a_chave_nas_respostas(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange
    rascunho = mundo.cenario.rascunho()

    # Act
    detalhe = client.get(f"{URL}/{rascunho.id}", headers=mundo.cabecalho).text
    lista = client.get(URL, headers=mundo.cabecalho).text

    # Assert
    for corpo in (detalhe, lista):
        assert "content_encrypted" not in corpo and CHAVE not in corpo
        assert "chave-ficticia" not in corpo


# endregion


# region Revisão
def test_deveria_editar_campos_variaveis_e_devolver_o_laudo_atualizado(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange
    rascunho = mundo.cenario.rascunho()

    # Act
    resposta = client.patch(
        f"{URL}/{rascunho.id}",
        json={"values": {"avaliacao": VALOR_RECONHECIVEL, "observacao": "Nota nova"}},
        headers=mundo.cabecalho,
    )

    # Assert
    corpo = resposta.json()
    assert resposta.status_code == 200 and corpo["values"]["avaliacao"] == VALOR_RECONHECIVEL
    assert corpo["blank_fields"] == []


@pytest.mark.parametrize(
    "valores", [{"nascimento": "ontem"}, {"clinica": "x"}, {"inexistente": "x"}]
)
def test_deveria_responder_422_para_valor_invalido_campo_fixo_ou_desconhecido(
    client: TestClient, mundo: Mundo, valores: dict[str, str]
) -> None:
    # Arrange
    rascunho = mundo.cenario.rascunho()

    # Act
    resposta = client.patch(
        f"{URL}/{rascunho.id}", json={"values": valores}, headers=mundo.cabecalho
    )

    # Assert
    assert resposta.status_code == 422
    assert "ontem" not in resposta.text


def test_deveria_responder_422_para_corpo_sem_valores_ou_com_campo_extra(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange
    rascunho = mundo.cenario.rascunho()

    # Act
    vazio = client.patch(f"{URL}/{rascunho.id}", json={"values": {}}, headers=mundo.cabecalho)
    extra = client.patch(
        f"{URL}/{rascunho.id}",
        json={"values": {"avaliacao": "x"}, "status": "approved"},
        headers=mundo.cabecalho,
    )

    # Assert
    assert (vazio.status_code, extra.status_code) == (422, 422)


@pytest.mark.parametrize("estado", ["generating", "failed"])
def test_deveria_responder_409_ao_editar_laudo_gerando_ou_falho(
    client: TestClient, mundo: Mundo, estado: str
) -> None:
    # Arrange
    laudo = mundo.cenario.rascunho(estado=estado)

    # Act
    resposta = client.patch(
        f"{URL}/{laudo.id}", json={"values": {"avaliacao": "x"}}, headers=mundo.cabecalho
    )

    # Assert
    assert resposta.status_code == 409


def test_deveria_aprovar_o_rascunho_e_recusar_aprovar_de_novo(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange
    rascunho = mundo.cenario.rascunho()

    # Act
    primeira = client.post(f"{URL}/{rascunho.id}/approve", headers=mundo.cabecalho)
    segunda = client.post(f"{URL}/{rascunho.id}/approve", headers=mundo.cabecalho)

    # Assert
    assert primeira.status_code == 200 and primeira.json()["status"] == "approved"
    assert primeira.json()["approved_at"] is not None and segunda.status_code == 409


def test_deveria_repetir_o_laudo_falho_com_202_e_recusar_fora_do_estado_falho(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange
    falho = mundo.cenario.rascunho(estado="failed")
    rascunho = mundo.cenario.rascunho()

    # Act
    repetido = client.post(f"{URL}/{falho.id}/retry", headers=mundo.cabecalho)
    recusado = client.post(f"{URL}/{rascunho.id}/retry", headers=mundo.cabecalho)

    # Assert
    assert repetido.status_code == 202 and repetido.json()["status"] == "generating"
    assert repetido.json()["job_id"] and recusado.status_code == 409


def test_deveria_excluir_o_laudo_e_responder_404_depois(client: TestClient, mundo: Mundo) -> None:
    # Arrange
    rascunho = mundo.cenario.rascunho()

    # Act
    exclusao = client.delete(f"{URL}/{rascunho.id}", headers=mundo.cabecalho)
    consulta = client.get(f"{URL}/{rascunho.id}", headers=mundo.cabecalho)

    # Assert
    assert exclusao.status_code == 204 and consulta.status_code == 404


def test_deveria_nao_gravar_valores_de_campos_em_log_nas_rotas_de_revisao(
    client: TestClient, mundo: Mundo, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    rascunho = mundo.cenario.rascunho()

    # Act
    with caplog.at_level(logging.DEBUG):
        client.patch(
            f"{URL}/{rascunho.id}",
            json={"values": {"avaliacao": VALOR_RECONHECIVEL}},
            headers=mundo.cabecalho,
        )
        client.post(f"{URL}/{rascunho.id}/approve", headers=mundo.cabecalho)
        client.delete(f"{URL}/{rascunho.id}", headers=mundo.cabecalho)

    # Assert
    registrado = " ".join(r.getMessage() for r in caplog.records)
    assert VALOR_RECONHECIVEL not in registrado and "Maria" not in registrado


def test_deveria_nao_expor_o_conteudo_do_laudo_na_resposta_de_erro_de_estado(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange
    laudo = mundo.cenario.rascunho(estado="generating")

    # Act
    resposta = client.post(f"{URL}/{laudo.id}/approve", headers=mundo.cabecalho)

    # Assert
    assert resposta.status_code == 409
    assert json.loads(resposta.text).keys() == {"detail"}


def test_deveria_responder_409_ao_editar_laudo_com_conteudo_ilegivel(
    client: TestClient, sessao_http: Session, mundo: Mundo
) -> None:
    # Arrange
    rascunho = mundo.cenario.rascunho()
    sessao_http.execute(
        text("UPDATE reports SET content_encrypted = 'corrompido' WHERE id = :id"),
        {"id": rascunho.id},
    )
    sessao_http.expire_all()  # o laudo em memória não pode mascarar o conteúdo corrompido

    # Act
    resposta = client.patch(
        f"{URL}/{rascunho.id}",
        json={"values": {"avaliacao": "Novo texto."}},
        headers=mundo.cabecalho,
    )

    # Assert
    assert resposta.status_code == 409
    assert json.loads(resposta.text).keys() == {"detail"}


# endregion
