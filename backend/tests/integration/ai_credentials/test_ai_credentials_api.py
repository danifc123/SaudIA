import logging
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.identity.models import Role, User
from app.modules.identity.services.ai_credential_service import (
    AICredentialNotFoundError,
    AICredentialService,
)
from app.shared.rls import bind_current_user

CHAVE = "chave-ficticia-ABCD1234"
URL = "/api/v1/ai-credential"
Autenticar = Callable[[User], dict[str, str]]
CORPO = {
    "provider": "openai_compatible",
    "model": "modelo-ficticio",
    "api_key": CHAVE,
    "base_url": "http://localhost:11434/v1",
}


@pytest.fixture
def profissional(criar_usuario: Callable[..., User], autenticar: Autenticar) -> dict[str, str]:
    return autenticar(criar_usuario())


def test_deveria_cadastrar_credencial_e_devolver_so_a_chave_mascarada(
    client: TestClient, profissional: dict[str, str]
) -> None:
    # Arrange e Act
    resposta = client.put(URL, json=CORPO, headers=profissional)
    consulta = client.get(URL, headers=profissional)

    # Assert
    assert resposta.status_code == 200
    assert resposta.json()["masked_key"] == "••••1234"
    for r in (resposta, consulta):
        assert CHAVE not in r.text
        assert "api_key" not in r.json()


def test_deveria_guardar_a_chave_cifrada_no_banco(
    client: TestClient, profissional: dict[str, str], sessao_http: Session
) -> None:
    # Arrange e Act
    client.put(URL, json=CORPO, headers=profissional)
    armazenado: str = sessao_http.execute(
        text("SELECT encrypted_api_key FROM ai_credentials")
    ).scalar_one()

    # Assert
    assert CHAVE not in armazenado


def test_deveria_substituir_a_credencial_mantendo_uma_so_por_profissional(
    client: TestClient, profissional: dict[str, str], sessao_http: Session
) -> None:
    # Arrange
    client.put(URL, json=CORPO, headers=profissional)

    # Act
    resposta = client.put(
        URL, json={**CORPO, "model": "outro", "api_key": "nova-chave-9999"}, headers=profissional
    )

    # Assert
    total: int = sessao_http.execute(text("SELECT count(*) FROM ai_credentials")).scalar_one()
    assert resposta.json()["model"] == "outro" and resposta.json()["masked_key"] == "••••9999"
    assert total == 1


def test_deveria_remover_a_credencial_e_informar_ausencia_na_consulta_seguinte(
    client: TestClient, profissional: dict[str, str], sessao_http: Session
) -> None:
    # Arrange
    client.put(URL, json=CORPO, headers=profissional)

    # Act
    remocao = client.delete(URL, headers=profissional)
    consulta = client.get(URL, headers=profissional)

    # Assert
    assert remocao.status_code == 204 and consulta.status_code == 404
    assert sessao_http.execute(text("SELECT count(*) FROM ai_credentials")).scalar_one() == 0


@pytest.mark.parametrize(
    "alteracao",
    [
        {"provider": "desconhecido"},
        {"base_url": "ftp://exemplo.test"},
        {"base_url": "http://api.publica.exemplo.com/v1"},
        {"base_url": "https://usuario:senha@exemplo.com/v1"},
        {"api_key": "   "},
    ],
)
def test_deveria_recusar_com_422_provedor_endereco_ou_chave_invalidos(
    client: TestClient,
    profissional: dict[str, str],
    sessao_http: Session,
    alteracao: dict[str, str],
) -> None:
    # Arrange e Act
    resposta = client.put(URL, json={**CORPO, **alteracao}, headers=profissional)

    # Assert
    assert resposta.status_code == 422
    assert sessao_http.execute(text("SELECT count(*) FROM ai_credentials")).scalar_one() == 0


def test_deveria_aceitar_https_publico_no_endereco_base(
    client: TestClient, profissional: dict[str, str]
) -> None:
    # Arrange e Act
    resposta = client.put(
        URL, json={**CORPO, "base_url": "https://openrouter.ai/api/v1/"}, headers=profissional
    )

    # Assert
    assert resposta.status_code == 200
    assert resposta.json()["base_url"] == "https://openrouter.ai/api/v1"


def test_deveria_responder_403_ao_admin_em_todas_as_rotas(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    admin = autenticar(criar_usuario(role=Role.ADMIN))

    # Act
    respostas = [
        client.put(URL, json=CORPO, headers=admin),
        client.get(URL, headers=admin),
        client.delete(URL, headers=admin),
        client.post(f"{URL}/test", headers=admin),
    ]

    # Assert
    assert [r.status_code for r in respostas] == [403] * 4


def test_deveria_responder_401_sem_autenticacao(client: TestClient) -> None:
    # Act e Assert
    assert client.get(URL).status_code == 401


def test_deveria_isolar_a_credencial_de_cada_profissional(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    a, b = autenticar(criar_usuario()), autenticar(criar_usuario())
    client.put(URL, json=CORPO, headers=a)

    # Act
    de_b = client.get(URL, headers=b)
    apagar_de_b = client.delete(URL, headers=b)
    de_a = client.get(URL, headers=a)

    # Assert
    assert de_b.status_code == 404 and apagar_de_b.status_code == 404
    assert de_a.status_code == 200 and de_a.json()["model"] == "modelo-ficticio"


def test_deveria_indicar_sucesso_no_teste_de_conexao(
    client: TestClient, profissional: dict[str, str], provedor_simulado: dict[str, int]
) -> None:
    # Arrange
    client.put(URL, json=CORPO, headers=profissional)

    # Act
    resposta = client.post(f"{URL}/test", headers=profissional)

    # Assert
    assert resposta.json() == {"ok": True, "error": None}
    assert provedor_simulado["chamadas"] == 1


def test_deveria_indicar_chave_invalida_no_teste_sem_revelar_a_chave(
    client: TestClient, profissional: dict[str, str], provedor_simulado: dict[str, int]
) -> None:
    # Arrange
    client.put(URL, json=CORPO, headers=profissional)
    provedor_simulado["status"] = 401

    # Act
    resposta = client.post(f"{URL}/test", headers=profissional)

    # Assert
    assert resposta.json() == {"ok": False, "error": "ai_invalid_key"}
    assert CHAVE not in resposta.text


def test_deveria_responder_404_no_teste_sem_credencial(
    client: TestClient, profissional: dict[str, str]
) -> None:
    # Act e Assert
    assert client.post(f"{URL}/test", headers=profissional).status_code == 404


def test_deveria_entregar_o_provedor_pronto_a_outro_modulo_sem_expor_a_chave(
    client: TestClient, criar_usuario: Callable[..., User], sessao_http: Session, settings: object
) -> None:
    # Arrange

    dono = criar_usuario()
    service = AICredentialService(sessao_http, dono.id, settings.encryption_key, allow_fake=True)  # type: ignore[attr-defined]
    bind_current_user(sessao_http, dono.id)
    service.save("fake", "m", CHAVE, None)

    # Act
    provedor = service.provider()

    # Assert
    assert provedor.name == "fake"
    assert CHAVE not in repr(vars(provedor))


def test_deveria_levantar_erro_claro_quando_o_profissional_nao_tem_credencial(
    criar_usuario: Callable[..., User], sessao_http: Session, settings: object
) -> None:
    # Arrange
    dono = criar_usuario()
    bind_current_user(sessao_http, dono.id)
    service = AICredentialService(sessao_http, dono.id, settings.encryption_key)  # type: ignore[attr-defined]

    # Act e Assert
    with pytest.raises(AICredentialNotFoundError):
        service.provider()


def test_deveria_registrar_nenhum_log_com_a_chave_ao_cadastrar_usar_falhar_e_remover(
    client: TestClient,
    profissional: dict[str, str],
    provedor_simulado: dict[str, int],
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    caplog.set_level(logging.DEBUG)

    # Act
    client.put(URL, json=CORPO, headers=profissional)
    client.post(f"{URL}/test", headers=profissional)
    provedor_simulado["status"] = 401
    client.post(f"{URL}/test", headers=profissional)
    client.delete(URL, headers=profissional)

    # Assert
    logs = " ".join(
        r.getMessage() for r in caplog.records if r.name not in ("httpx", "httpcore", "asyncio")
    )
    assert logs and CHAVE not in logs and "1234" not in logs


@pytest.mark.parametrize("base_url", [None, "", "   "])
def test_deveria_exigir_endereco_base_no_provedor_compativel_com_openai(
    client: TestClient, profissional: dict[str, str], sessao_http: Session, base_url: str | None
) -> None:
    # Arrange
    corpo = {**CORPO, "base_url": base_url}

    # Act
    resposta = client.put(URL, json=corpo, headers=profissional)

    # Assert
    total: int = sessao_http.execute(text("SELECT count(*) FROM ai_credentials")).scalar_one()
    assert resposta.status_code == 422 and total == 0


def test_deveria_aceitar_openai_sem_endereco_base_usando_o_padrao_do_provedor(
    client: TestClient, profissional: dict[str, str]
) -> None:
    # Arrange
    corpo = {"provider": "openai", "model": "modelo-ficticio", "api_key": CHAVE}

    # Act
    resposta = client.put(URL, json=corpo, headers=profissional)

    # Assert
    assert resposta.status_code == 200 and resposta.json()["base_url"] is None


def test_deveria_informar_se_o_profissional_tem_credencial_sem_ver_a_de_outro(
    criar_usuario: Callable[..., User], sessao_http: Session, settings: object
) -> None:
    # Arrange
    chave: str = settings.encryption_key  # type: ignore[attr-defined]
    a, b = criar_usuario(), criar_usuario()
    bind_current_user(sessao_http, a.id)
    AICredentialService(sessao_http, a.id, chave, allow_fake=True).save("fake", "m", CHAVE, None)

    # Act
    bind_current_user(sessao_http, b.id)
    de_b = AICredentialService(sessao_http, b.id, chave).exists()
    bind_current_user(sessao_http, a.id)
    de_a = AICredentialService(sessao_http, a.id, chave).exists()

    # Assert
    assert (de_a, de_b) == (True, False)
