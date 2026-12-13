import json
import logging
import re
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from app.modules.identity.models import Role, User
from tests.support.pdfs import gerar_pdf

URL = "/api/v1/templates"
CRED = "/api/v1/ai-credential"
Autenticar = Callable[[User], dict[str, str]]
INEXISTENTE = "00000000-0000-0000-0000-000000000000"
NOME_RECONHECIVEL = "Nome-Ficticio-Reconhecivel"
ESTRUTURA: dict[str, Any] = {
    "schema_version": 1,
    "blocks": [{"type": "text", "id": "t", "text": "{{campo}}"}],
    "fields": [{"id": "campo", "label": "Campo", "kind": "variable", "instruction": "Preencher"}],
}


def _enviar(
    client: TestClient,
    cabecalho: dict[str, str],
    *,
    nome: str = "Avaliação",
    pdf: bytes | None = None,
    declaracao: str | None = "true",
) -> Any:
    dados = {"name": nome}
    if declaracao is not None:
        dados["declaration"] = declaracao
    arquivo = {"file": ("modelo.pdf", pdf if pdf is not None else gerar_pdf(), "application/pdf")}
    return client.post(URL, data=dados, files=arquivo, headers=cabecalho)


@pytest.fixture
def profissional(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> dict[str, str]:
    """Profissional autenticado, já com credencial de IA (provedor falso de testes)."""
    cabecalho = autenticar(criar_usuario())
    client.put(
        CRED,
        json={"provider": "fake", "model": "m", "api_key": "chave-ficticia"},
        headers=cabecalho,
    )
    return cabecalho


@pytest.fixture
def em_revisao(sessao_http: Session, client: TestClient, profissional: dict[str, str]) -> str:
    """Id de um modelo do profissional já extraído (em revisão)."""
    modelo = _enviar(client, profissional).json()["template_id"]
    sessao_http.execute(
        text("UPDATE templates SET status = 'review', content = CAST(:c AS jsonb) WHERE id = :id"),
        {"c": json.dumps(ESTRUTURA), "id": modelo},
    )
    return str(modelo)


# region Envio
def test_deveria_responder_202_com_os_ids_e_deixar_o_modelo_importando(
    client: TestClient, profissional: dict[str, str], sessao_http: Session
) -> None:
    # Arrange e Act
    resposta = _enviar(client, profissional)

    # Assert
    corpo = resposta.json()
    consulta = client.get(f"{URL}/{corpo['template_id']}", headers=profissional).json()
    assert resposta.status_code == 202 and corpo["job_id"]
    assert (consulta["status"], consulta["has_original"], consulta["page_count"]) == (
        "importing",
        True,
        1,
    )
    assert "original_encrypted" not in consulta


@pytest.mark.parametrize("declaracao", [None, "false"])
def test_deveria_recusar_com_422_sem_a_declaracao_e_nao_gravar_nem_enfileirar(
    client: TestClient, profissional: dict[str, str], sessao_http: Session, declaracao: str | None
) -> None:
    # Arrange e Act
    resposta = _enviar(client, profissional, declaracao=declaracao)

    # Assert
    assert resposta.status_code == 422
    assert sessao_http.execute(text("SELECT count(*) FROM templates")).scalar_one() == 0
    assert sessao_http.execute(text("SELECT count(*) FROM jobs")).scalar_one() == 0


@pytest.mark.parametrize("pdf", [b"isto nao e um pdf", b"%PDF-1.4\ncorrompido", gerar_pdf(11)])
def test_deveria_recusar_com_422_arquivo_que_nao_e_pdf_valido_ou_passa_do_limite(
    client: TestClient, profissional: dict[str, str], sessao_http: Session, pdf: bytes
) -> None:
    # Arrange e Act
    resposta = _enviar(client, profissional, pdf=pdf)

    # Assert
    assert resposta.status_code == 422
    assert sessao_http.execute(text("SELECT count(*) FROM templates")).scalar_one() == 0


def test_deveria_recusar_com_422_arquivo_acima_do_tamanho_maximo(
    client: TestClient, profissional: dict[str, str]
) -> None:
    # Arrange
    grande = b"%PDF-" + b"0" * (10 * 1024 * 1024 + 1)

    # Act
    resposta = _enviar(client, profissional, pdf=grande)

    # Assert
    assert resposta.status_code == 422


def test_deveria_recusar_com_409_nome_repetido_e_falta_de_credencial(
    client: TestClient,
    profissional: dict[str, str],
    criar_usuario: Callable[..., User],
    autenticar: Autenticar,
) -> None:
    # Arrange
    _enviar(client, profissional, nome="Avaliação")
    sem_credencial = autenticar(criar_usuario())

    # Act
    repetido = _enviar(client, profissional, nome="AVALIAÇÃO")
    sem_cred = _enviar(client, sem_credencial)

    # Assert
    assert repetido.status_code == 409 and sem_cred.status_code == 409


def test_deveria_responder_403_ao_admin_e_401_sem_autenticacao(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    admin = autenticar(criar_usuario(role=Role.ADMIN))

    # Act e Assert
    assert _enviar(client, admin).status_code == 403
    assert client.get(URL, headers=admin).status_code == 403
    assert client.get(f"{URL}/{INEXISTENTE}/original", headers=admin).status_code == 403
    assert client.get(URL).status_code == 401


# endregion


# region Consulta, edição e confirmação
def test_deveria_listar_so_os_modelos_do_dono_com_filtro_de_estado_e_sem_o_original(
    client: TestClient, em_revisao: str, profissional: dict[str, str]
) -> None:
    # Arrange
    _enviar(client, profissional, nome="Evolução")

    # Act
    todos = client.get(URL, headers=profissional).json()
    revisao = client.get(URL, params={"status": "review"}, headers=profissional).json()
    invalido = client.get(URL, params={"status": "qualquer"}, headers=profissional)

    # Assert
    assert [m["name"] for m in todos] == ["Avaliação", "Evolução"]
    assert [m["status"] for m in revisao] == ["review"]
    assert invalido.status_code == 422
    assert all("content" not in m and "original_encrypted" not in m for m in todos)


def test_deveria_editar_confirmar_e_voltar_para_revisao_ao_editar_de_novo(
    client: TestClient, em_revisao: str, profissional: dict[str, str]
) -> None:
    # Arrange
    alvo = f"{URL}/{em_revisao}"
    nova = {
        **ESTRUTURA,
        "fields": [{"id": "campo", "label": "Campo", "kind": "fixed", "value": "Fixo"}],
    }

    # Act
    editado = client.patch(
        alvo, json={"content": nova, "name": "Avaliação v2"}, headers=profissional
    )
    confirmado = client.post(f"{alvo}/confirm", headers=profissional)
    reeditado = client.patch(alvo, json={"content": ESTRUTURA}, headers=profissional)

    # Assert
    assert editado.status_code == 200 and editado.json()["name"] == "Avaliação v2"
    assert editado.json()["content"]["fields"][0]["kind"] == "fixed"
    assert confirmado.json()["status"] == "confirmed" and confirmado.json()["confirmed_at"]
    assert reeditado.json()["status"] == "review" and reeditado.json()["confirmed_at"] is None


def test_deveria_responder_422_a_edicao_invalida_e_409_a_modelo_importando(
    client: TestClient, em_revisao: str, profissional: dict[str, str]
) -> None:
    # Arrange
    importando = _enviar(client, profissional, nome="Outro").json()["template_id"]
    invalida = {**ESTRUTURA, "blocks": [{"type": "text", "id": "t", "text": "{{fantasma}}"}]}

    # Act
    r_invalida = client.patch(
        f"{URL}/{em_revisao}", json={"content": invalida}, headers=profissional
    )
    r_importando = client.patch(
        f"{URL}/{importando}", json={"content": ESTRUTURA}, headers=profissional
    )
    r_confirmar = client.post(f"{URL}/{importando}/confirm", headers=profissional)

    # Assert
    assert r_invalida.status_code == 422 and "fantasma" in r_invalida.text
    assert r_importando.status_code == 409 and r_confirmar.status_code == 409
    assert client.get(f"{URL}/{em_revisao}", headers=profissional).json()["content"] == ESTRUTURA


def test_deveria_rejeitar_campos_desconhecidos_na_edicao(
    client: TestClient, em_revisao: str, profissional: dict[str, str]
) -> None:
    # Act
    resposta = client.patch(
        f"{URL}/{em_revisao}", json={"status": "confirmed"}, headers=profissional
    )

    # Assert
    assert resposta.status_code == 422


def test_deveria_nao_devolver_o_conteudo_enviado_no_422_de_formato_do_corpo(
    client: TestClient, em_revisao: str, profissional: dict[str, str]
) -> None:
    # Arrange
    segredo = "valor-ficticio-que-nao-pode-voltar"

    # Act
    resposta = client.patch(
        f"{URL}/{em_revisao}", json={"content": segredo, "name": 1}, headers=profissional
    )

    # Assert
    assert resposta.status_code == 422
    assert segredo not in resposta.text


def test_deveria_recusar_nome_acima_do_limite_no_envio_e_na_edicao(
    client: TestClient, em_revisao: str, profissional: dict[str, str]
) -> None:
    # Arrange
    longo = "x" * 121

    # Act
    envio = _enviar(client, profissional, nome=longo)
    edicao = client.patch(f"{URL}/{em_revisao}", json={"name": longo}, headers=profissional)

    # Assert
    assert envio.status_code == 422 and edicao.status_code == 422


def test_deveria_listar_sem_carregar_o_pdf_original_do_banco(
    client: TestClient, em_revisao: str, profissional: dict[str, str], sessao_http: Session
) -> None:
    # Arrange
    consultas: list[str] = []
    motor = sessao_http.get_bind()
    capturar = lambda _c, _cur, statement, *_a: consultas.append(statement)  # noqa: E731
    event.listen(motor, "before_cursor_execute", capturar)

    # Act
    try:
        resposta = client.get(URL, headers=profissional)
    finally:
        event.remove(motor, "before_cursor_execute", capturar)

    # Assert
    assert resposta.json()[0]["has_original"] is True
    lidas = [c for c in consultas if re.search(r"templates\.original_encrypted(?! IS NOT NULL)", c)]
    assert lidas == []


# endregion


# region Original, reimportação e exclusão
def test_deveria_responder_409_sem_detalhes_quando_o_original_guardado_nao_pode_ser_lido(
    client: TestClient, profissional: dict[str, str], sessao_http: Session
) -> None:
    # Arrange
    modelo = _enviar(client, profissional).json()["template_id"]
    sessao_http.execute(
        text("UPDATE templates SET original_encrypted = decode('00ff', 'hex') WHERE id = :id"),
        {"id": modelo},
    )

    # Act
    resposta = client.get(f"{URL}/{modelo}/original", headers=profissional)

    # Assert
    assert resposta.status_code == 409
    assert "Traceback" not in resposta.text and "Fernet" not in resposta.text


def test_deveria_baixar_o_original_igual_ao_enviado_sem_cache_e_com_nome_fixo(
    client: TestClient, profissional: dict[str, str]
) -> None:
    # Arrange
    pdf = gerar_pdf(2)
    modelo = _enviar(client, profissional, pdf=pdf).json()["template_id"]

    # Act
    resposta = client.get(f"{URL}/{modelo}/original", headers=profissional)

    # Assert
    assert resposta.status_code == 200 and resposta.content == pdf
    assert resposta.headers["content-type"] == "application/pdf"
    assert "no-store" in resposta.headers["cache-control"]
    assert "modelo.pdf" not in resposta.headers.get("content-disposition", "")


def test_deveria_apagar_o_original_mantendo_o_modelo_e_recusar_a_reimportacao_depois(
    client: TestClient, em_revisao: str, profissional: dict[str, str], sessao_http: Session
) -> None:
    # Arrange
    alvo = f"{URL}/{em_revisao}"

    # Act
    apagado = client.delete(f"{alvo}/original", headers=profissional)
    baixar = client.get(f"{alvo}/original", headers=profissional)
    reimportar = client.post(f"{alvo}/reimport", headers=profissional)

    # Assert
    detalhe = client.get(alvo, headers=profissional).json()
    guardado: bytes | None = sessao_http.execute(
        text("SELECT original_encrypted FROM templates")
    ).scalar_one()
    assert (
        apagado.status_code == 204 and baixar.status_code == 404 and reimportar.status_code == 409
    )
    assert detalhe["has_original"] is False and detalhe["content"] == ESTRUTURA and guardado is None


def test_deveria_reimportar_com_o_original_respondendo_202_e_voltando_a_importando(
    client: TestClient, em_revisao: str, profissional: dict[str, str]
) -> None:
    # Act
    resposta = client.post(f"{URL}/{em_revisao}/reimport", headers=profissional)

    # Assert
    assert resposta.status_code == 202 and resposta.json()["template_id"] == em_revisao
    assert client.get(f"{URL}/{em_revisao}", headers=profissional).json()["status"] == "importing"


def test_deveria_excluir_o_modelo_por_completo(
    client: TestClient, em_revisao: str, profissional: dict[str, str], sessao_http: Session
) -> None:
    # Act
    excluido = client.delete(f"{URL}/{em_revisao}", headers=profissional)

    # Assert
    assert excluido.status_code == 204
    assert client.get(f"{URL}/{em_revisao}", headers=profissional).status_code == 404
    assert sessao_http.execute(text("SELECT count(*) FROM templates")).scalar_one() == 0


# endregion


# region Isolamento e logs
def test_deveria_responder_404_identico_ao_inexistente_a_outro_profissional_em_todas_as_rotas(
    client: TestClient,
    em_revisao: str,
    criar_usuario: Callable[..., User],
    autenticar: Autenticar,
) -> None:
    # Arrange
    de_outro = autenticar(criar_usuario())
    tentativas: list[tuple[str, str, dict[str, Any] | None]] = [
        ("get", "", None),
        ("patch", "", {"name": "Invasor"}),
        ("post", "/confirm", None),
        ("post", "/reimport", None),
        ("get", "/original", None),
        ("delete", "/original", None),
        ("delete", "", None),
    ]

    # Act
    respostas = [
        (
            client.request(m, f"{URL}/{em_revisao}{sufixo}", headers=de_outro, json=corpo),
            client.request(m, f"{URL}/{INEXISTENTE}{sufixo}", headers=de_outro, json=corpo),
        )
        for m, sufixo, corpo in tentativas
    ]

    # Assert
    for real, fantasma in respostas:
        assert real.status_code == fantasma.status_code == 404
        assert real.json() == fantasma.json()
    assert client.get(URL, headers=de_outro).json() == []


def test_deveria_nao_registrar_em_log_o_nome_nem_o_conteudo_do_modelo(
    client: TestClient, profissional: dict[str, str], caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    caplog.set_level(logging.DEBUG)

    # Act
    modelo = _enviar(client, profissional, nome=NOME_RECONHECIVEL).json()["template_id"]
    client.post(f"{URL}/{modelo}/confirm", headers=profissional)
    client.delete(f"{URL}/{modelo}", headers=profissional)

    # Assert
    logs = " ".join(
        r.getMessage()
        for r in caplog.records
        # Clientes de rede e do loop de eventos não fazem parte do módulo e não recebem conteúdo
        if r.name not in ("httpx", "httpcore", "asyncio")
    )
    assert "template_created" in logs and NOME_RECONHECIVEL not in logs


# endregion
