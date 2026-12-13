"""Isolamento da fila: por RLS no banco, pela API e na função de reserva."""

import uuid
from collections.abc import Callable
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import CursorResult, Engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.modules.identity.models import Role, User
from app.shared.jobs.service import JobService
from app.shared.rls import bind_current_user

URL = "/api/v1/jobs"
Autenticar = Callable[[User], dict[str, str]]
INEXISTENTE = "00000000-0000-0000-0000-000000000000"


def _inserir_tarefa(sessao: Session, dono: uuid.UUID, tipo: str) -> None:
    sessao.execute(
        text(
            "INSERT INTO jobs (id, owner_id, type, payload, status, attempts, max_attempts,"
            " run_after) VALUES (gen_random_uuid(), :dono, :tipo, '{}', 'pending', 0, 3, now())"
        ),
        {"dono": dono, "tipo": tipo},
    )


@pytest.fixture
def dois_donos(
    sessao_da_aplicacao: Session, criar_usuario: Callable[..., User]
) -> tuple[Session, uuid.UUID, uuid.UUID]:
    a, b = criar_usuario().id, criar_usuario().id
    for dono, tipo in ((a, "de-a"), (b, "de-b")):
        bind_current_user(sessao_da_aplicacao, dono)
        _inserir_tarefa(sessao_da_aplicacao, dono, tipo)
    return sessao_da_aplicacao, a, b


def test_deveria_devolver_so_as_tarefas_do_contexto_mesmo_sem_filtro_na_consulta(
    dois_donos: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, _ = dois_donos
    bind_current_user(sessao, a)

    # Act
    tipos: list[str] = list(sessao.execute(text("SELECT type FROM jobs")).scalars().all())

    # Assert
    assert tipos == ["de-a"]


def test_deveria_recusar_insercao_de_tarefa_em_nome_de_outro_dono(
    dois_donos: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, b = dois_donos
    bind_current_user(sessao, a)

    # Act e Assert
    with pytest.raises(DBAPIError), sessao.begin_nested():
        _inserir_tarefa(sessao, b, "invasora")


def test_deveria_ignorar_alteracao_e_exclusao_de_tarefa_de_outro_dono(
    dois_donos: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, b = dois_donos
    bind_current_user(sessao, a)

    # Act
    alterada = cast(
        CursorResult[Any],
        sessao.execute(text("UPDATE jobs SET status = 'failed' WHERE owner_id = :b"), {"b": b}),
    ).rowcount
    removida = cast(
        CursorResult[Any], sessao.execute(text("DELETE FROM jobs WHERE owner_id = :b"), {"b": b})
    ).rowcount

    # Assert
    bind_current_user(sessao, b)
    estado: str = sessao.execute(text("SELECT status FROM jobs")).scalar_one()
    assert (alterada, removida, estado) == (0, 0, "pending")


def test_deveria_devolver_so_identificadores_na_funcao_de_reserva(
    sessao_da_aplicacao: Session, criar_usuario: Callable[..., User]
) -> None:
    # Arrange
    dono = criar_usuario().id
    bind_current_user(sessao_da_aplicacao, dono)
    JobService(sessao_da_aplicacao, dono).enqueue("exemplo", {"segredo": "conteudo-ficticio"})
    from datetime import UTC, datetime

    # Act
    linha = sessao_da_aplicacao.execute(
        text("SELECT * FROM claim_next_job(:agora, 300)"), {"agora": datetime.now(UTC)}
    ).one()

    # Assert
    assert set(linha._fields) == {"job_id", "job_owner_id", "job_type"}
    assert "conteudo-ficticio" not in str(tuple(linha))


def test_deveria_responder_ao_dono_com_estado_e_sem_o_payload(
    client: TestClient,
    sessao_da_aplicacao: Session,
    criar_usuario: Callable[..., User],
    autenticar: Autenticar,
) -> None:
    # Arrange
    usuario = criar_usuario()
    bind_current_user(sessao_da_aplicacao, usuario.id)
    job = JobService(sessao_da_aplicacao, usuario.id).enqueue("exemplo", {"x": "payload-ficticio"})

    # Act
    resposta = client.get(f"{URL}/{job.id}", headers=autenticar(usuario))

    # Assert
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "pending"
    assert "payload" not in resposta.json() and "payload-ficticio" not in resposta.text


def test_deveria_retornar_404_identico_ao_inexistente_para_tarefa_de_outro_profissional(
    client: TestClient,
    sessao_da_aplicacao: Session,
    criar_usuario: Callable[..., User],
    autenticar: Autenticar,
) -> None:
    # Arrange
    a, b = criar_usuario(), criar_usuario()
    bind_current_user(sessao_da_aplicacao, a.id)
    job = JobService(sessao_da_aplicacao, a.id).enqueue("exemplo", {})
    cabecalho_b = autenticar(b)

    # Act
    de_outro = client.get(f"{URL}/{job.id}", headers=cabecalho_b)
    fantasma = client.get(f"{URL}/{INEXISTENTE}", headers=cabecalho_b)

    # Assert
    assert de_outro.status_code == fantasma.status_code == 404
    assert de_outro.json() == fantasma.json()


def test_deveria_responder_403_ao_admin_na_consulta_de_tarefa(
    client: TestClient, criar_usuario: Callable[..., User], autenticar: Autenticar
) -> None:
    # Arrange
    admin = autenticar(criar_usuario(role=Role.ADMIN))

    # Act e Assert
    assert client.get(f"{URL}/{INEXISTENTE}", headers=admin).status_code == 403


def test_deveria_entregar_a_mesma_tarefa_a_um_so_worker_quando_dois_disputam(
    engine: Engine, esquema_migrado: None
) -> None:
    # Arrange
    from datetime import UTC, datetime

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
        conexao.execute(
            text(
                "INSERT INTO jobs (id, owner_id, type, payload, status, attempts, max_attempts,"
                " run_after) VALUES (gen_random_uuid(), :dono, 'unica', '{}', 'pending', 0, 3,"
                " now() - interval '1 minute')"
            ),
            {"dono": usuario},
        )
    agora = datetime.now(UTC)
    consulta = text("SELECT job_id FROM claim_next_job(:agora, 300)")

    # Act: duas conexões reais, a primeira ainda sem confirmar quando a segunda tenta reservar
    try:
        with engine.connect() as primeira, engine.connect() as segunda:
            reservada = primeira.execute(consulta, {"agora": agora}).first()
            concorrente = segunda.execute(consulta, {"agora": agora}).first()
            primeira.rollback()
            segunda.rollback()
    finally:
        with engine.begin() as conexao:
            conexao.execute(text("DELETE FROM users WHERE id = :id"), {"id": usuario})

    # Assert
    assert reservada is not None
    assert concorrente is None
