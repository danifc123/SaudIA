from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app.modules.identity.models import User

PACIENTES = "/api/v1/patients"
Autenticar = Callable[[User], dict[str, str]]


@pytest.fixture
def cabecalho(criar_usuario: Callable[..., User], autenticar: Autenticar) -> dict[str, str]:
    """Cabeçalho de um profissional fictício autenticado."""
    return autenticar(criar_usuario())


def _criar(client: TestClient, cabecalho: dict[str, str], **dados: object):  # type: ignore[no-untyped-def]
    corpo = {"name": "Maria Fictícia"} | dados
    return client.post(PACIENTES, json=corpo, headers=cabecalho)


# region Cadastro


def test_deveria_criar_paciente_com_dados_minimos_sem_expor_o_dono(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange / Act
    resposta = _criar(client, cabecalho)

    # Assert
    corpo = resposta.json()
    assert resposta.status_code == 201
    assert set(corpo) == {"id", "name", "identification_number", "birth_date", "archived_at"}
    assert corpo["name"] == "Maria Fictícia"
    assert corpo["identification_number"] is None
    assert corpo["archived_at"] is None


def test_deveria_criar_paciente_completo(client: TestClient, cabecalho: dict[str, str]) -> None:
    # Arrange / Act
    resposta = _criar(client, cabecalho, identification_number="0123", birth_date="2015-03-09")

    # Assert
    assert resposta.status_code == 201
    assert resposta.json()["identification_number"] == "0123"
    assert resposta.json()["birth_date"] == "2015-03-09"


@pytest.mark.parametrize(
    "dados",
    [
        {"name": ""},
        {"name": "   "},
        {"name": "Maria Fictícia", "birth_date": "2999-01-01"},
        {"name": "Maria Fictícia", "cpf": "000.000.000-00"},
        {"name": "Maria Fictícia", "owner_id": "00000000-0000-0000-0000-000000000000"},
        {},
    ],
)
def test_deveria_retornar_422_com_nome_em_branco_data_futura_ou_campo_extra(
    client: TestClient, cabecalho: dict[str, str], dados: dict[str, str]
) -> None:
    # Arrange / Act
    resposta = client.post(PACIENTES, json=dados, headers=cabecalho)
    lista = client.get(PACIENTES, headers=cabecalho).json()

    # Assert
    assert resposta.status_code == 422
    assert lista == []


def test_deveria_retornar_409_com_homonimo(client: TestClient, cabecalho: dict[str, str]) -> None:
    # Arrange
    _criar(client, cabecalho)

    # Act
    repetido = _criar(client, cabecalho, name="maria   fictícia")
    com_numero = _criar(client, cabecalho, identification_number="0123")

    # Assert
    assert repetido.status_code == 409
    assert com_numero.status_code == 201


# endregion

# region Consulta e listagem


def test_deveria_listar_somente_os_pacientes_do_profissional_logado(
    client: TestClient,
    cabecalho: dict[str, str],
    criar_usuario: Callable[..., User],
    autenticar: Autenticar,
) -> None:
    # Arrange
    outro = autenticar(criar_usuario())
    _criar(client, cabecalho, name="Ana Fictícia")
    _criar(client, outro, name="Bia Fictícia")

    # Act
    resposta = client.get(PACIENTES, headers=cabecalho)

    # Assert
    assert [p["name"] for p in resposta.json()] == ["Ana Fictícia"]


def test_deveria_buscar_por_parte_do_nome_e_paginar(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    for nome in ("Ana Fictícia", "Anita Fictícia", "Bia Fictícia"):
        _criar(client, cabecalho, name=nome)

    # Act
    busca = client.get(PACIENTES, params={"q": "AN"}, headers=cabecalho)
    pagina = client.get(PACIENTES, params={"limit": 1, "offset": 1}, headers=cabecalho)
    invalido = client.get(PACIENTES, params={"limit": 500}, headers=cabecalho)

    # Assert
    assert [p["name"] for p in busca.json()] == ["Ana Fictícia", "Anita Fictícia"]
    assert [p["name"] for p in pagina.json()] == ["Anita Fictícia"]
    assert invalido.status_code == 422


def test_deveria_consultar_paciente_proprio(client: TestClient, cabecalho: dict[str, str]) -> None:
    # Arrange
    criado = _criar(client, cabecalho).json()

    # Act
    resposta = client.get(f"{PACIENTES}/{criado['id']}", headers=cabecalho)

    # Assert
    assert resposta.status_code == 200
    assert resposta.json() == criado


# endregion

# region Edição, arquivamento e exclusão


def test_deveria_editar_somente_os_campos_enviados(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    criado = _criar(client, cabecalho, identification_number="0123").json()

    # Act
    resposta = client.patch(
        f"{PACIENTES}/{criado['id']}", json={"name": "Maria Souza Fictícia"}, headers=cabecalho
    )

    # Assert
    assert resposta.status_code == 200
    assert resposta.json()["name"] == "Maria Souza Fictícia"
    assert resposta.json()["identification_number"] == "0123"


def test_deveria_retornar_409_ao_renomear_para_um_homonimo(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    _criar(client, cabecalho, name="Ana Fictícia")
    bia = _criar(client, cabecalho, name="Bia Fictícia").json()

    # Act
    resposta = client.patch(
        f"{PACIENTES}/{bia['id']}", json={"name": "Ana Fictícia"}, headers=cabecalho
    )
    consulta = client.get(f"{PACIENTES}/{bia['id']}", headers=cabecalho).json()

    # Assert
    assert resposta.status_code == 409
    assert consulta["name"] == "Bia Fictícia"


@pytest.mark.parametrize(
    "dados",
    [
        {"owner_id": "00000000-0000-0000-0000-000000000000"},
        {"name": None},
        {"cpf": "000.000.000-00"},
    ],
)
def test_deveria_recusar_troca_de_dono_nome_nulo_ou_campo_extra_na_edicao(
    client: TestClient, cabecalho: dict[str, str], dados: dict[str, object]
) -> None:
    # Arrange
    criado = _criar(client, cabecalho).json()

    # Act
    resposta = client.patch(f"{PACIENTES}/{criado['id']}", json=dados, headers=cabecalho)

    # Assert
    assert resposta.status_code == 422


def test_deveria_arquivar_ocultar_da_lista_e_desarquivar(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    criado = _criar(client, cabecalho).json()

    # Act
    arquivado = client.post(f"{PACIENTES}/{criado['id']}/archive", headers=cabecalho)
    lista_padrao = client.get(PACIENTES, headers=cabecalho).json()
    lista_com = client.get(PACIENTES, params={"include_archived": True}, headers=cabecalho).json()
    desarquivado = client.post(f"{PACIENTES}/{criado['id']}/unarchive", headers=cabecalho)

    # Assert
    assert arquivado.json()["archived_at"] is not None
    assert lista_padrao == []
    assert len(lista_com) == 1
    assert desarquivado.json()["archived_at"] is None


def test_deveria_retornar_409_ao_excluir_paciente_ativo(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    criado = _criar(client, cabecalho).json()

    # Act
    resposta = client.delete(f"{PACIENTES}/{criado['id']}", headers=cabecalho)

    # Assert
    assert resposta.status_code == 409
    assert client.get(f"{PACIENTES}/{criado['id']}", headers=cabecalho).status_code == 200


def test_deveria_retornar_204_ao_excluir_paciente_arquivado(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    criado = _criar(client, cabecalho).json()
    client.post(f"{PACIENTES}/{criado['id']}/archive", headers=cabecalho)

    # Act
    resposta = client.delete(f"{PACIENTES}/{criado['id']}", headers=cabecalho)

    # Assert
    assert resposta.status_code == 204
    assert client.get(f"{PACIENTES}/{criado['id']}", headers=cabecalho).status_code == 404


# endregion


def test_deveria_listar_no_maximo_50_pacientes_quando_o_limite_nao_for_informado(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    for numero in range(51):
        _criar(client, cabecalho, name=f"Paciente Fictício {numero:03d}")

    # Act
    padrao = client.get(PACIENTES, headers=cabecalho)
    maximo = client.get(PACIENTES, params={"limit": 200}, headers=cabecalho)

    # Assert
    assert len(padrao.json()) == 50
    assert len(maximo.json()) == 51


def test_deveria_continuar_consultavel_pelo_identificador_apos_arquivar(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    criado = _criar(client, cabecalho).json()
    client.post(f"{PACIENTES}/{criado['id']}/archive", headers=cabecalho)

    # Act
    consulta = client.get(f"{PACIENTES}/{criado['id']}", headers=cabecalho)

    # Assert
    assert consulta.status_code == 200
    assert consulta.json()["archived_at"] is not None
