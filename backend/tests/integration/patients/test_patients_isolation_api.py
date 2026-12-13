import logging
import uuid
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app.modules.identity.models import Role, User, UserStatus

PACIENTES = "/api/v1/patients"
Autenticar = Callable[[User], dict[str, str]]
INEXISTENTE = "00000000-0000-0000-0000-000000000000"


@pytest.fixture
def dois_profissionais(
    criar_usuario: Callable[..., User], autenticar: Autenticar
) -> tuple[dict[str, str], dict[str, str]]:
    """Cabeçalhos de dois profissionais fictícios autenticados (A e B)."""
    return autenticar(criar_usuario()), autenticar(criar_usuario())


def test_deveria_retornar_404_identico_ao_inexistente_quando_outro_profissional_mexer_no_paciente(
    client: TestClient, dois_profissionais: tuple[dict[str, str], dict[str, str]]
) -> None:
    # Arrange
    a, b = dois_profissionais
    paciente = client.post(PACIENTES, json={"name": "Maria Fictícia"}, headers=a).json()
    alvo = f"{PACIENTES}/{paciente['id']}"
    fantasma = f"{PACIENTES}/{INEXISTENTE}"

    # Act
    tentativas: list[tuple[str, str, dict[str, str] | None]] = [
        ("get", "", None),
        ("patch", "", {"name": "Invasor"}),
        ("post", "/archive", None),
        ("post", "/unarchive", None),
        ("delete", "", None),
    ]
    respostas = [
        (
            client.request(metodo, alvo + sufixo, headers=b, json=corpo),
            client.request(metodo, fantasma + sufixo, headers=b, json=corpo),
        )
        for metodo, sufixo, corpo in tentativas
    ]

    # Assert
    for de_outro, de_fantasma in respostas:
        assert de_outro.status_code == de_fantasma.status_code == 404
        assert de_outro.json() == de_fantasma.json()
    intacto = client.get(alvo, headers=a).json()
    assert intacto == paciente


def test_deveria_manter_registros_independentes_quando_dois_profissionais_atendem_a_mesma_pessoa(
    client: TestClient, dois_profissionais: tuple[dict[str, str], dict[str, str]]
) -> None:
    # Arrange
    a, b = dois_profissionais
    de_a = client.post(PACIENTES, json={"name": "Maria Fictícia"}, headers=a)
    de_b = client.post(PACIENTES, json={"name": "Maria Fictícia"}, headers=b)

    # Act
    client.patch(
        f"{PACIENTES}/{de_a.json()['id']}", json={"identification_number": "0123"}, headers=a
    )
    lista_a = client.get(PACIENTES, headers=a).json()
    lista_b = client.get(PACIENTES, headers=b).json()

    # Assert
    assert de_a.status_code == de_b.status_code == 201
    assert de_a.json()["id"] != de_b.json()["id"]
    assert [p["identification_number"] for p in lista_a] == ["0123"]
    assert [p["identification_number"] for p in lista_b] == [None]


@pytest.mark.parametrize(
    ("metodo", "caminho", "corpo"),
    [
        ("get", "", None),
        ("post", "", {"name": "Maria Fictícia"}),
        ("get", f"/{INEXISTENTE}", None),
        ("patch", f"/{INEXISTENTE}", {"name": "X"}),
        ("post", f"/{INEXISTENTE}/archive", None),
        ("post", f"/{INEXISTENTE}/unarchive", None),
        ("delete", f"/{INEXISTENTE}", None),
    ],
)
def test_deveria_retornar_403_quando_admin_chamar_qualquer_rota_de_pacientes(
    client: TestClient,
    criar_usuario: Callable[..., User],
    autenticar: Autenticar,
    metodo: str,
    caminho: str,
    corpo: dict[str, str] | None,
) -> None:
    # Arrange
    admin = autenticar(criar_usuario(role=Role.ADMIN))

    # Act
    resposta = client.request(metodo, PACIENTES + caminho, headers=admin, json=corpo)

    # Assert
    assert resposta.status_code == 403


def test_deveria_retornar_401_sem_token(client: TestClient) -> None:
    # Arrange / Act
    listagem = client.get(PACIENTES)
    criacao = client.post(PACIENTES, json={"name": "Maria Fictícia"})

    # Assert
    assert listagem.status_code == criacao.status_code == 401


def test_deveria_retornar_401_quando_conta_estiver_suspensa(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    profissional = criar_usuario()
    cabecalho = autenticar(profissional)
    profissional.status = UserStatus.SUSPENDED.value

    # Act
    resposta = client.get(PACIENTES, headers=cabecalho)

    # Assert
    assert resposta.status_code == 401


def test_deveria_nao_registrar_nome_nem_termo_de_busca_nos_logs(
    client: TestClient,
    dois_profissionais: tuple[dict[str, str], dict[str, str]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    a, _ = dois_profissionais
    caplog.set_level(logging.DEBUG)
    nome, numero, nascimento, termo = "Zulmira Fictícia", "98765", "2014-02-03", "zulmira"

    # Act
    criado = client.post(
        PACIENTES,
        json={"name": nome, "identification_number": numero, "birth_date": nascimento},
        headers=a,
    ).json()
    client.get(PACIENTES, params={"q": termo}, headers=a)
    client.post(f"{PACIENTES}/{criado['id']}/archive", headers=a)
    client.delete(f"{PACIENTES}/{criado['id']}", headers=a)

    # Assert (o log do cliente HTTP de teste, `httpx`, não faz parte da aplicação)
    da_aplicacao = "\n".join(
        r.getMessage()
        for r in caplog.records
        if r.name.split(".")[0] not in {"httpx", "httpcore", "asyncio"}
    )
    assert "saudia.access" in {r.name for r in caplog.records}
    for sensivel in (nome, "Zulmira", numero, nascimento, termo):
        assert sensivel not in da_aplicacao
    assert isinstance(uuid.UUID(criado["id"]), uuid.UUID)
