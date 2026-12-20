"""Isolamento HTTP dos laudos: outro profissional e o admin nunca alcançam o conteúdo."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.identity.models import Role, User
from tests.integration.reports.cenario import Cenario
from tests.support.clock import RelogioFalso

URL = "/api/v1/reports"
INEXISTENTE = "00000000-0000-0000-0000-000000000000"
Autenticar = Callable[[User], dict[str, str]]
Requisicao = tuple[str, str, dict[str, Any] | None]

ROTAS_POR_ID: list[tuple[str, str, dict[str, Any] | None]] = [
    ("GET", "", None),
    ("PATCH", "", {"values": {"avaliacao": "x"}}),
    ("POST", "/approve", None),
    ("POST", "/retry", None),
    ("DELETE", "", None),
]


class Mundo:
    """Dois profissionais, o laudo do primeiro e o admin."""

    def __init__(
        self,
        sessao: Session,
        relogio: RelogioFalso,
        criar_usuario: Callable[..., User],
        autenticar: Autenticar,
    ) -> None:
        dono, outro, admin = criar_usuario(), criar_usuario(), criar_usuario(role=Role.ADMIN)
        self.cabecalho_dono, self.cabecalho_outro = autenticar(dono), autenticar(outro)
        self.cabecalho_admin = autenticar(admin)
        self.cenario = Cenario(sessao, relogio, dono.id).com_credencial()
        self.laudo = self.cenario.rascunho()
        self.outro_dono_id = outro.id


@pytest.fixture
def mundo(
    sessao_http: Session,
    relogio: RelogioFalso,
    criar_usuario: Callable[..., User],
    autenticar: Autenticar,
) -> Mundo:
    return Mundo(sessao_http, relogio, criar_usuario, autenticar)


def _chamar(
    client: TestClient, metodo: str, caminho: str, corpo: dict[str, Any] | None, cabecalho: Any
) -> Any:
    return client.request(metodo, caminho, json=corpo, headers=cabecalho)


@pytest.mark.parametrize(("metodo", "sufixo", "corpo"), ROTAS_POR_ID)
def test_deveria_responder_404_identico_ao_inexistente_para_laudo_de_outro_profissional(
    client: TestClient, mundo: Mundo, metodo: str, sufixo: str, corpo: dict[str, Any] | None
) -> None:
    # Arrange
    do_outro = f"{URL}/{mundo.laudo.id}{sufixo}"
    inexistente = f"{URL}/{INEXISTENTE}{sufixo}"

    # Act
    alheio = _chamar(client, metodo, do_outro, corpo, mundo.cabecalho_outro)
    ausente = _chamar(client, metodo, inexistente, corpo, mundo.cabecalho_outro)

    # Assert
    assert alheio.status_code == ausente.status_code == 404
    assert alheio.json() == ausente.json()


def test_deveria_manter_o_laudo_intacto_depois_das_tentativas_de_outro_profissional(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange
    for metodo, sufixo, corpo in ROTAS_POR_ID:
        _chamar(client, metodo, f"{URL}/{mundo.laudo.id}{sufixo}", corpo, mundo.cabecalho_outro)

    # Act
    resposta = client.get(f"{URL}/{mundo.laudo.id}", headers=mundo.cabecalho_dono)

    # Assert
    corpo = resposta.json()
    assert resposta.status_code == 200 and corpo["status"] == "draft"
    assert corpo["values"]["avaliacao"] == "Texto reconhecivel do rascunho"


def test_deveria_listar_so_os_laudos_de_cada_dono(client: TestClient, mundo: Mundo) -> None:
    # Arrange e Act
    do_dono = client.get(URL, headers=mundo.cabecalho_dono).json()
    do_outro = client.get(URL, headers=mundo.cabecalho_outro).json()

    # Assert
    assert [r["id"] for r in do_dono] == [str(mundo.laudo.id)] and do_outro == []


def test_deveria_recusar_criar_laudo_com_modelo_ou_paciente_de_outro_profissional(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange
    pedido = {
        "template_id": str(mundo.cenario.modelo.id),
        "patient_id": str(mundo.cenario.paciente.id),
        "file_ids": [str(i) for i in mundo.cenario.ids],
        "files_confirmed": True,
    }

    # Act
    resposta = client.post(URL, json=pedido, headers=mundo.cabecalho_outro)

    # Assert
    assert resposta.status_code == 404


@pytest.mark.parametrize(
    ("metodo", "caminho", "corpo"),
    [
        ("GET", "", None),
        ("POST", "", {"files_confirmed": True}),
        ("GET", "/x", None),
        ("PATCH", "/x", {"values": {"a": "b"}}),
        ("POST", "/x/approve", None),
        ("POST", "/x/retry", None),
        ("DELETE", "/x", None),
    ],
)
def test_deveria_negar_o_acesso_do_admin_a_qualquer_rota_de_laudos(
    client: TestClient,
    mundo: Mundo,
    metodo: str,
    caminho: str,
    corpo: dict[str, Any] | None,
) -> None:
    # Arrange
    caminho = caminho.replace("/x", f"/{mundo.laudo.id}")

    # Act
    resposta = _chamar(client, metodo, f"{URL}{caminho}", corpo, mundo.cabecalho_admin)

    # Assert
    assert resposta.status_code == 403


def test_deveria_responder_401_sem_login(client: TestClient, mundo: Mundo) -> None:
    # Act
    resposta = client.get(f"{URL}/{mundo.laudo.id}")

    # Assert
    assert resposta.status_code == 401
