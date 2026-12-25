"""Rotas de imagens do modelo: /api/v1/templates/{id}/assets."""

import io
import json
import re
import uuid
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.identity.models import Role, User
from app.modules.templates.services.images import MAX_IMAGE_BYTES
from app.shared.rls import bind_current_user
from tests.support.images import gerar_jpeg, gerar_png

BASE = "/api/v1/templates"
INEXISTENTE = "00000000-0000-0000-0000-000000000000"
Autenticar = Callable[[User], dict[str, str]]
ESTRUTURA_COM_LOGO = {
    "schema_version": 2,
    "blocks": [{"type": "image", "id": "logo", "role": "logo", "width_mm": 30, "height_mm": 15}],
    "fields": [],
}


@pytest.fixture
def dono(criar_usuario: Callable[..., User]) -> User:
    return criar_usuario()


@pytest.fixture
def profissional(dono: User, autenticar: Autenticar) -> dict[str, str]:
    return autenticar(dono)


def _criar_modelo(sessao: Session, dono: User, status: str = "review") -> str:
    modelo = uuid.uuid4()
    bind_current_user(sessao, dono.id)
    sessao.execute(
        text(
            "INSERT INTO templates (id, owner_id, name, status, page_count, content,"
            " declared_no_patient_data_at)"
            " VALUES (:id, :dono, :nome, :status, 1, CAST(:c AS jsonb), now())"
        ),
        {
            "id": modelo,
            "dono": dono.id,
            "nome": f"Modelo {modelo.hex[:6]}",
            "status": status,
            "c": json.dumps(ESTRUTURA_COM_LOGO),
        },
    )
    return str(modelo)


@pytest.fixture
def modelo(sessao_http: Session, dono: User) -> str:
    """Id de um modelo do profissional em revisão."""
    return _criar_modelo(sessao_http, dono)


def _enviar(
    client: TestClient,
    cabecalho: dict[str, str],
    modelo: str,
    dados: bytes | None = None,
    **formulario: str,
) -> Any:
    arquivo = {"file": ("logo.png", dados if dados is not None else gerar_png(), "image/png")}
    return client.post(f"{BASE}/{modelo}/assets", data=formulario, files=arquivo, headers=cabecalho)


# region Envio
def test_deveria_responder_201_com_os_metadados_da_imagem_enviada_sem_o_conteudo(
    client: TestClient, profissional: dict[str, str], modelo: str
) -> None:
    # Arrange e Act
    resposta = _enviar(client, profissional, modelo, gerar_png(40, 20), role="logo")

    # Assert
    corpo = resposta.json()
    assert resposta.status_code == 201
    assert set(corpo) == {"id", "role", "mime", "width_px", "height_px", "source", "created_at"}
    assert (corpo["role"], corpo["mime"], corpo["source"]) == ("logo", "image/png", "uploaded")
    assert (corpo["width_px"], corpo["height_px"]) == (40, 20)


def test_deveria_usar_o_papel_imagem_quando_o_papel_nao_e_informado(
    client: TestClient, profissional: dict[str, str], modelo: str
) -> None:
    # Arrange e Act
    resposta = _enviar(client, profissional, modelo, gerar_jpeg())

    # Assert
    assert resposta.status_code == 201 and resposta.json()["role"] == "image"


@pytest.mark.parametrize(
    "dados",
    [b"nao sou uma imagem", b"x" * (MAX_IMAGE_BYTES + 1), b""],
    ids=["texto", "acima-de-2mb", "vazio"],
)
def test_deveria_recusar_com_422_arquivo_invalido_sem_ecoar_o_conteudo(
    client: TestClient, profissional: dict[str, str], modelo: str, dados: bytes
) -> None:
    # Arrange e Act
    resposta = _enviar(client, profissional, modelo, dados)

    # Assert
    assert resposta.status_code == 422
    assert "nao sou uma imagem" not in resposta.text
    assert client.get(f"{BASE}/{modelo}/assets", headers=profissional).json() == []


def test_deveria_recusar_com_422_imagem_com_lado_acima_de_4000_pixels(
    client: TestClient, profissional: dict[str, str], modelo: str
) -> None:
    # Arrange e Act
    resposta = _enviar(client, profissional, modelo, gerar_png(4001, 10))

    # Assert
    assert resposta.status_code == 422


def test_deveria_recusar_com_422_papel_desconhecido(
    client: TestClient, profissional: dict[str, str], modelo: str
) -> None:
    # Arrange e Act
    resposta = _enviar(client, profissional, modelo, role="banner")

    # Assert
    assert resposta.status_code == 422


def test_deveria_recusar_com_422_a_decima_primeira_imagem(
    client: TestClient, profissional: dict[str, str], modelo: str
) -> None:
    # Arrange
    for _ in range(10):
        assert _enviar(client, profissional, modelo).status_code == 201

    # Act
    resposta = _enviar(client, profissional, modelo)

    # Assert
    assert resposta.status_code == 422
    assert len(client.get(f"{BASE}/{modelo}/assets", headers=profissional).json()) == 10


@pytest.mark.parametrize("status", ["importing", "failed"])
def test_deveria_recusar_com_409_imagem_em_modelo_importando_ou_falho(
    client: TestClient,
    sessao_http: Session,
    dono: User,
    profissional: dict[str, str],
    status: str,
) -> None:
    # Arrange
    modelo = _criar_modelo(sessao_http, dono, status)

    # Act
    resposta = _enviar(client, profissional, modelo)

    # Assert
    assert resposta.status_code == 409


# endregion


# region Consulta, download e exclusão
def test_deveria_listar_os_metadados_das_imagens_do_modelo(
    client: TestClient, profissional: dict[str, str], modelo: str
) -> None:
    # Arrange
    enviada = _enviar(client, profissional, modelo, role="logo").json()

    # Act
    resposta = client.get(f"{BASE}/{modelo}/assets", headers=profissional)

    # Assert
    assert resposta.status_code == 200
    assert [i["id"] for i in resposta.json()] == [enviada["id"]]
    assert "content" not in resposta.text


def test_deveria_baixar_a_imagem_com_o_tipo_correto_sem_cache_e_sem_adivinhar_o_tipo(
    client: TestClient, profissional: dict[str, str], modelo: str
) -> None:
    # Arrange
    enviada = _enviar(client, profissional, modelo, gerar_png(40, 20), role="logo").json()

    # Act
    resposta = client.get(f"{BASE}/{modelo}/assets/{enviada['id']}", headers=profissional)

    # Assert
    assert resposta.status_code == 200
    assert resposta.headers["content-type"] == "image/png"
    assert resposta.headers["cache-control"] == "no-store"
    assert resposta.headers["x-content-type-options"] == "nosniff"
    assert Image.open(io.BytesIO(resposta.content)).size == (40, 20)


def test_deveria_excluir_a_imagem_livre_e_responder_404_depois(
    client: TestClient, profissional: dict[str, str], modelo: str
) -> None:
    # Arrange
    enviada = _enviar(client, profissional, modelo).json()
    url = f"{BASE}/{modelo}/assets/{enviada['id']}"

    # Act
    exclusao = client.delete(url, headers=profissional)

    # Assert
    assert exclusao.status_code == 204
    assert client.get(url, headers=profissional).status_code == 404


def test_deveria_recusar_com_409_a_exclusao_de_imagem_usada_pela_estrutura(
    client: TestClient, profissional: dict[str, str], modelo: str, sessao_http: Session
) -> None:
    # Arrange
    enviada = _enviar(client, profissional, modelo).json()
    estrutura = json.loads(json.dumps(ESTRUTURA_COM_LOGO))
    estrutura["blocks"][0]["asset_id"] = enviada["id"]
    sessao_http.execute(
        text("UPDATE templates SET content = CAST(:c AS jsonb) WHERE id = :id"),
        {"c": json.dumps(estrutura), "id": modelo},
    )

    # Act
    resposta = client.delete(f"{BASE}/{modelo}/assets/{enviada['id']}", headers=profissional)

    # Assert
    assert resposta.status_code == 409
    assert (
        client.get(f"{BASE}/{modelo}/assets/{enviada['id']}", headers=profissional).status_code
        == 200
    )


def test_deveria_responder_404_para_modelo_ou_imagem_inexistente(
    client: TestClient, profissional: dict[str, str], modelo: str
) -> None:
    # Arrange e Act
    respostas = [
        client.get(f"{BASE}/{INEXISTENTE}/assets", headers=profissional),
        client.get(f"{BASE}/{modelo}/assets/{INEXISTENTE}", headers=profissional),
        client.delete(f"{BASE}/{modelo}/assets/{INEXISTENTE}", headers=profissional),
        _enviar(client, profissional, INEXISTENTE),
    ]

    # Assert
    assert [r.status_code for r in respostas] == [404, 404, 404, 404]


# endregion


# region Isolamento e privacidade
def test_deveria_responder_404_identico_para_imagem_de_outro_profissional_e_inexistente(
    client: TestClient,
    criar_usuario: Callable[..., User],
    autenticar: Autenticar,
    profissional: dict[str, str],
    modelo: str,
) -> None:
    # Arrange
    enviada = _enviar(client, profissional, modelo).json()
    intruso = autenticar(criar_usuario())

    # Act
    reais = [
        client.get(f"{BASE}/{modelo}/assets", headers=intruso),
        client.get(f"{BASE}/{modelo}/assets/{enviada['id']}", headers=intruso),
        client.delete(f"{BASE}/{modelo}/assets/{enviada['id']}", headers=intruso),
        _enviar(client, intruso, modelo),
    ]
    fantasmas = [
        client.get(f"{BASE}/{INEXISTENTE}/assets", headers=intruso),
        client.get(f"{BASE}/{INEXISTENTE}/assets/{INEXISTENTE}", headers=intruso),
        client.delete(f"{BASE}/{INEXISTENTE}/assets/{INEXISTENTE}", headers=intruso),
        _enviar(client, intruso, INEXISTENTE),
    ]

    # Assert
    assert [r.status_code for r in reais] == [404] * 4
    assert [r.status_code for r in fantasmas] == [404] * 4
    assert [r.json() for r in reais[:1]] == [r.json() for r in fantasmas[:1]]
    assert [r.json() for r in reais[3:]] == [r.json() for r in fantasmas[3:]]
    assert reais[1].json() == fantasmas[1].json()
    assert reais[2].json() == fantasmas[2].json()
    assert (
        client.get(f"{BASE}/{modelo}/assets", headers=profissional).json()[0]["id"]
        == (enviada["id"])
    )


def test_deveria_recusar_com_403_o_admin_em_todas_as_rotas_de_imagens(
    client: TestClient,
    criar_usuario: Callable[..., User],
    autenticar: Autenticar,
    modelo: str,
) -> None:
    # Arrange
    admin = autenticar(criar_usuario(role=Role.ADMIN))

    # Act
    respostas = [
        client.get(f"{BASE}/{modelo}/assets", headers=admin),
        client.get(f"{BASE}/{modelo}/assets/{INEXISTENTE}", headers=admin),
        client.delete(f"{BASE}/{modelo}/assets/{INEXISTENTE}", headers=admin),
        _enviar(client, admin, modelo),
    ]

    # Assert
    assert [r.status_code for r in respostas] == [403] * 4


def test_deveria_exigir_autenticacao_nas_rotas_de_imagens(client: TestClient, modelo: str) -> None:
    # Arrange e Act
    resposta = client.get(f"{BASE}/{modelo}/assets")

    # Assert
    assert resposta.status_code == 401


@pytest.mark.parametrize("dados", [b"nao e imagem", gerar_png()], ids=["falha", "sucesso"])
def test_deveria_registrar_log_sem_nome_do_arquivo_nem_conteudo_no_envio(
    client: TestClient,
    profissional: dict[str, str],
    modelo: str,
    caplog: pytest.LogCaptureFixture,
    dados: bytes,
) -> None:
    # Arrange
    caplog.set_level("DEBUG")
    arquivo = {"file": ("exame-da-maria-silva.png", dados, "image/png")}

    # Act
    client.post(f"{BASE}/{modelo}/assets", files=arquivo, headers=profissional)

    # Assert
    mensagens = [r.getMessage() for r in caplog.records if r.name == "saudia.templates"]
    permitida = re.compile(r"^event=template_asset_added template=\S+ asset=\S+ code=-$")
    assert all(permitida.match(m) for m in mensagens)
    assert len(mensagens) == (1 if dados == gerar_png() else 0)
    assert "maria-silva" not in caplog.text and "nao e imagem" not in caplog.text


# endregion
