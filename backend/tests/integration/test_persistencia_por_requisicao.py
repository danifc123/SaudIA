"""Regressão: o que um service grava precisa sobreviver ao fim da sessão da requisição.

Os demais testes usam uma sessão transacional compartilhada, que esconde a falta de `commit`.
Aqui cada operação roda numa sessão própria, que é fechada (como o `get_session` de produção),
e o resultado é relido por outra conexão.
"""

import json
import uuid
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.modules.identity.services.ai_credential_service import AICredentialService
from app.modules.templates.services.template_service import TemplateService
from app.shared.rls import bind_current_user
from tests.support.pdfs import gerar_pdf

CHAVE = Fernet.generate_key().decode()
ESTRUTURA: dict[str, Any] = {
    "schema_version": 1,
    "blocks": [{"type": "text", "id": "t", "text": "{{campo}}"}],
    "fields": [{"id": "campo", "label": "Campo", "kind": "variable", "instruction": "Preencher"}],
}


@pytest.fixture
def dono(engine: Engine, esquema_migrado: None) -> Iterator[uuid.UUID]:
    """Profissional fictício realmente gravado no banco; removido (em cascata) ao final."""
    usuario = uuid.uuid4()
    with engine.begin() as conexao:
        conexao.execute(
            text(
                "INSERT INTO users (id, email, name, password_hash, role, status,"
                " must_change_password, totp_enabled, failed_attempts) VALUES (:id, :email,"
                " 'Fictício', 'hash', 'profissional', 'active', false, false, 0)"
            ),
            {"id": usuario, "email": f"{usuario.hex[:10]}@exemplo.test"},
        )
    yield usuario
    with engine.begin() as conexao:
        conexao.execute(text("DELETE FROM jobs WHERE owner_id = :id"), {"id": usuario})
        conexao.execute(text("DELETE FROM users WHERE id = :id"), {"id": usuario})


@pytest.fixture
def requisicao(engine: Engine, dono: uuid.UUID) -> Callable[[Callable[[Session], Any]], Any]:
    """Executa `acao` numa sessão nova, como uma requisição, e fecha a sessão em seguida."""
    fabrica = sessionmaker(bind=engine, expire_on_commit=False)

    def executar(acao: Callable[[Session], Any]) -> Any:
        with fabrica() as sessao:
            bind_current_user(sessao, dono)
            return acao(sessao)

    return executar


def _credenciais(sessao: Session, dono: uuid.UUID) -> AICredentialService:
    return AICredentialService(sessao, dono, CHAVE, allow_fake=True)


def _modelos(sessao: Session, dono: uuid.UUID) -> TemplateService:
    return TemplateService(sessao, dono, CHAVE, _credenciais(sessao, dono))


def _contar(engine: Engine, tabela: str, dono: uuid.UUID) -> int:
    with engine.connect() as conexao:
        return int(
            conexao.execute(
                text(f"SELECT count(*) FROM {tabela} WHERE owner_id = :id"), {"id": dono}
            ).scalar_one()
        )


def _salvar_credencial(requisicao: Callable[..., Any], dono: uuid.UUID) -> None:
    requisicao(lambda s: _credenciais(s, dono).save("fake", "m", "chave-ficticia", None))


def _criar_modelo(requisicao: Callable[..., Any], dono: uuid.UUID) -> uuid.UUID:
    _salvar_credencial(requisicao, dono)
    modelo = requisicao(
        lambda s: _modelos(s, dono).create("Avaliação", gerar_pdf(), declaration=True)
    )
    return uuid.UUID(str(modelo.id))


def _em_revisao(engine: Engine, modelo: uuid.UUID) -> None:
    with engine.begin() as conexao:
        conexao.execute(
            text(
                "UPDATE templates SET status = 'review', content = CAST(:c AS jsonb) WHERE id = :id"
            ),
            {"c": json.dumps(ESTRUTURA), "id": modelo},
        )


def _estado(engine: Engine, modelo: uuid.UUID) -> tuple[str, bool]:
    with engine.connect() as conexao:
        linha = conexao.execute(
            text("SELECT status, original_encrypted IS NOT NULL FROM templates WHERE id = :id"),
            {"id": modelo},
        ).one()
    return str(linha[0]), bool(linha[1])


def test_deveria_persistir_a_credencial_de_ia_depois_de_fechar_a_sessao(
    engine: Engine, dono: uuid.UUID, requisicao: Callable[..., Any]
) -> None:
    # Arrange: sem credencial

    # Act
    _salvar_credencial(requisicao, dono)

    # Assert
    assert _contar(engine, "ai_credentials", dono) == 1


def test_deveria_apagar_de_verdade_a_credencial_de_ia_depois_de_fechar_a_sessao(
    engine: Engine, dono: uuid.UUID, requisicao: Callable[..., Any]
) -> None:
    # Arrange
    _salvar_credencial(requisicao, dono)

    # Act
    requisicao(lambda s: _credenciais(s, dono).delete())

    # Assert
    assert _contar(engine, "ai_credentials", dono) == 0


def test_deveria_persistir_o_modelo_e_a_tarefa_de_importacao_depois_de_fechar_a_sessao(
    engine: Engine, dono: uuid.UUID, requisicao: Callable[..., Any]
) -> None:
    # Arrange: credencial cadastrada pela própria requisição

    # Act
    _criar_modelo(requisicao, dono)

    # Assert
    assert _contar(engine, "templates", dono) == 1
    assert _contar(engine, "jobs", dono) == 1


def test_deveria_persistir_a_edicao_e_a_confirmacao_do_modelo(
    engine: Engine, dono: uuid.UUID, requisicao: Callable[..., Any]
) -> None:
    # Arrange
    modelo = _criar_modelo(requisicao, dono)
    _em_revisao(engine, modelo)

    # Act
    requisicao(lambda s: _modelos(s, dono).update(modelo, name="Outro nome"))
    requisicao(lambda s: _modelos(s, dono).confirm(modelo))

    # Assert
    with engine.connect() as conexao:
        nome: str = conexao.execute(
            text("SELECT name FROM templates WHERE id = :id"), {"id": modelo}
        ).scalar_one()
    assert nome == "Outro nome" and _estado(engine, modelo)[0] == "confirmed"


def test_deveria_persistir_a_reimportacao_com_nova_tarefa(
    engine: Engine, dono: uuid.UUID, requisicao: Callable[..., Any]
) -> None:
    # Arrange
    modelo = _criar_modelo(requisicao, dono)
    _em_revisao(engine, modelo)

    # Act
    requisicao(lambda s: _modelos(s, dono).reimport(modelo))

    # Assert
    assert _estado(engine, modelo)[0] == "importing"
    assert _contar(engine, "jobs", dono) == 2


def test_deveria_persistir_a_exclusao_do_original_e_do_modelo(
    engine: Engine, dono: uuid.UUID, requisicao: Callable[..., Any]
) -> None:
    # Arrange
    modelo = _criar_modelo(requisicao, dono)

    # Act
    requisicao(lambda s: _modelos(s, dono).delete_original(modelo))
    sem_original = _estado(engine, modelo)
    requisicao(lambda s: _modelos(s, dono).delete(modelo))

    # Assert
    assert sem_original[1] is False
    assert _contar(engine, "templates", dono) == 0
