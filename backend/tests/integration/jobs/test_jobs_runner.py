import logging
import uuid
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.shared.jobs.errors import PermanentJobError, RetryableJobError
from app.shared.jobs.models import Job
from app.shared.jobs.registry import JobRegistry
from app.shared.jobs.repository import JobRepository
from app.shared.jobs.runner import JobRunner
from app.shared.jobs.service import JobService
from app.shared.rls import bind_current_user
from tests.support.clock import RelogioFalso

TEXTO_RECONHECIVEL = "conteudo-ficticio-reconhecivel"
CriarDono = Callable[[], uuid.UUID]


def _enfileirar(
    fabrica: sessionmaker[Session],
    relogio: RelogioFalso,
    dono: uuid.UUID,
    tipo: str = "exemplo",
    payload: dict[str, Any] | None = None,
    max_attempts: int = 3,
) -> uuid.UUID:
    with fabrica() as sessao:
        bind_current_user(sessao, dono)
        job = JobService(sessao, dono, relogio).enqueue(
            tipo, payload or {}, max_attempts=max_attempts
        )
        sessao.commit()
        return job.id


def _estado(fabrica: sessionmaker[Session], dono: uuid.UUID, job_id: uuid.UUID) -> Job:
    with fabrica() as sessao:
        bind_current_user(sessao, dono)
        job = sessao.get(Job, job_id)
        assert job is not None
        return job


def test_deveria_gravar_a_tarefa_como_pendente_sem_executar_ao_enfileirar(
    fabrica: sessionmaker[Session], relogio: RelogioFalso, criar_dono: CriarDono
) -> None:
    # Arrange
    dono = criar_dono()

    # Act
    job_id = _enfileirar(fabrica, relogio, dono, payload={"paciente_id": "x"})

    # Assert
    job = _estado(fabrica, dono, job_id)
    assert (job.status, job.attempts) == ("pending", 0)


def test_deveria_concluir_a_tarefa_e_guardar_o_resultado_quando_o_executor_tem_sucesso(
    fabrica: sessionmaker[Session],
    registro: JobRegistry,
    executor: JobRunner,
    relogio: RelogioFalso,
    criar_dono: CriarDono,
) -> None:
    # Arrange
    registro.register("exemplo", lambda sessao, job: {"ok": True})
    dono = criar_dono()
    job_id = _enfileirar(fabrica, relogio, dono)

    # Act
    processou = executor.run_once()

    # Assert
    job = _estado(fabrica, dono, job_id)
    assert processou is True
    assert (job.status, job.result, job.attempts) == ("succeeded", {"ok": True}, 1)


def test_deveria_retornar_falso_quando_a_fila_esta_vazia(executor: JobRunner) -> None:
    # Act e Assert
    assert executor.run_once() is False


def test_deveria_marcar_falha_quando_o_tipo_nao_tem_executor_e_seguir_com_as_demais(
    fabrica: sessionmaker[Session],
    registro: JobRegistry,
    executor: JobRunner,
    relogio: RelogioFalso,
    criar_dono: CriarDono,
) -> None:
    # Arrange
    registro.register("conhecido", lambda sessao, job: None)
    dono = criar_dono()
    orfa = _enfileirar(fabrica, relogio, dono, tipo="desconhecido")
    relogio.avancar(seconds=1)
    boa = _enfileirar(fabrica, relogio, dono, tipo="conhecido")
    relogio.avancar(seconds=1)

    # Act
    executor.run_once()
    executor.run_once()

    # Assert
    assert _estado(fabrica, dono, orfa).error_code == "no_handler"
    assert _estado(fabrica, dono, orfa).status == "failed"
    assert _estado(fabrica, dono, boa).status == "succeeded"


def test_deveria_repetir_apos_a_espera_e_concluir_quando_a_falha_for_temporaria(
    fabrica: sessionmaker[Session],
    registro: JobRegistry,
    executor: JobRunner,
    relogio: RelogioFalso,
    criar_dono: CriarDono,
) -> None:
    # Arrange
    chamadas = {"n": 0}

    def instavel(sessao: Session, job: Job) -> dict[str, object]:
        chamadas["n"] += 1
        if chamadas["n"] == 1:
            raise RetryableJobError("ai_rate_limit")
        return {"tentativas": job.attempts}

    registro.register("exemplo", instavel)
    dono = criar_dono()
    job_id = _enfileirar(fabrica, relogio, dono)

    # Act
    executor.run_once()
    antes_da_espera = executor.run_once()
    relogio.avancar(seconds=30)
    depois_da_espera = executor.run_once()

    # Assert
    job = _estado(fabrica, dono, job_id)
    assert antes_da_espera is False and depois_da_espera is True
    assert (job.status, job.attempts, job.result) == ("succeeded", 2, {"tentativas": 2})


def test_deveria_marcar_falha_definitiva_ao_esgotar_as_tentativas_de_erro_repetivel(
    fabrica: sessionmaker[Session],
    registro: JobRegistry,
    executor: JobRunner,
    relogio: RelogioFalso,
    criar_dono: CriarDono,
) -> None:
    # Arrange
    def sempre_falha(sessao: Session, job: Job) -> None:
        raise RetryableJobError("ai_unavailable")

    registro.register("exemplo", sempre_falha)
    dono = criar_dono()
    job_id = _enfileirar(fabrica, relogio, dono, max_attempts=2)

    # Act
    executor.run_once()
    relogio.avancar(seconds=30)
    executor.run_once()

    # Assert
    job = _estado(fabrica, dono, job_id)
    assert (job.status, job.attempts, job.error_code) == ("failed", 2, "ai_unavailable")


def test_deveria_falhar_sem_novas_tentativas_quando_o_erro_for_permanente(
    fabrica: sessionmaker[Session],
    registro: JobRegistry,
    executor: JobRunner,
    relogio: RelogioFalso,
    criar_dono: CriarDono,
) -> None:
    # Arrange
    def recusa(sessao: Session, job: Job) -> None:
        raise PermanentJobError("ai_invalid_key")

    registro.register("exemplo", recusa)
    dono = criar_dono()
    job_id = _enfileirar(fabrica, relogio, dono)

    # Act
    executor.run_once()

    # Assert
    job = _estado(fabrica, dono, job_id)
    assert (job.status, job.attempts, job.error_code) == ("failed", 1, "ai_invalid_key")


def test_deveria_falhar_com_codigo_generico_e_desfazer_a_escrita_quando_o_executor_quebra(
    fabrica: sessionmaker[Session],
    registro: JobRegistry,
    executor: JobRunner,
    relogio: RelogioFalso,
    criar_dono: CriarDono,
) -> None:
    # Arrange
    def quebra(sessao: Session, job: Job) -> None:
        sessao.execute(
            text(
                "INSERT INTO ai_credentials (id, owner_id, provider, model, encrypted_api_key,"
                " key_suffix) VALUES (gen_random_uuid(), :dono, 'fake', 'm', 'c', 'abcd')"
            ),
            {"dono": job.owner_id},
        )
        raise RuntimeError(TEXTO_RECONHECIVEL)

    registro.register("exemplo", quebra)
    dono = criar_dono()
    job_id = _enfileirar(fabrica, relogio, dono)

    # Act
    executor.run_once()

    # Assert
    job = _estado(fabrica, dono, job_id)
    with fabrica() as sessao:
        bind_current_user(sessao, dono)
        escritas: int = sessao.execute(text("SELECT count(*) FROM ai_credentials")).scalar_one()
    assert (job.status, job.error_code) == ("failed", "unexpected_error")
    assert TEXTO_RECONHECIVEL not in str(job.error_code) and escritas == 0


def test_deveria_devolver_a_tarefa_a_fila_quando_o_prazo_da_reserva_expira(
    fabrica: sessionmaker[Session],
    registro: JobRegistry,
    executor: JobRunner,
    relogio: RelogioFalso,
    criar_dono: CriarDono,
) -> None:
    # Arrange
    registro.register("exemplo", lambda sessao, job: {"ok": True})
    dono = criar_dono()
    job_id = _enfileirar(fabrica, relogio, dono)
    with fabrica() as sessao:  # um worker reserva e some, sem concluir
        JobRepository(sessao).claim_next(relogio(), 300)
        sessao.commit()
    antes = executor.run_once()
    relogio.avancar(seconds=301)

    # Act
    depois = executor.run_once()

    # Assert
    job = _estado(fabrica, dono, job_id)
    assert antes is False and depois is True
    assert (job.status, job.attempts) == ("succeeded", 2)


def test_deveria_executar_o_executor_no_contexto_do_dono_sem_ver_tarefas_de_outro(
    fabrica: sessionmaker[Session],
    registro: JobRegistry,
    executor: JobRunner,
    relogio: RelogioFalso,
    criar_dono: CriarDono,
) -> None:
    # Arrange
    def conta_visiveis(sessao: Session, job: Job) -> dict[str, object]:
        donos: list[uuid.UUID] = list(
            sessao.execute(text("SELECT DISTINCT owner_id FROM jobs")).scalars().all()
        )
        return {"donos": [str(d) for d in donos]}

    registro.register("exemplo", conta_visiveis)
    a, b = criar_dono(), criar_dono()
    job_a = _enfileirar(fabrica, relogio, a)
    _enfileirar(fabrica, relogio, b, tipo="outro")
    relogio.avancar(seconds=1)

    # Act
    executor.run_once()

    # Assert
    assert _estado(fabrica, a, job_a).result == {"donos": [str(a)]}


def test_deveria_nao_registrar_em_log_o_payload_nem_o_resultado_da_tarefa(
    fabrica: sessionmaker[Session],
    registro: JobRegistry,
    executor: JobRunner,
    relogio: RelogioFalso,
    criar_dono: CriarDono,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    caplog.set_level(logging.DEBUG)

    def executa(sessao: Session, job: Job) -> dict[str, object]:
        if job.payload.get("falha"):
            raise RuntimeError(TEXTO_RECONHECIVEL)
        return {"texto": TEXTO_RECONHECIVEL}

    registro.register("exemplo", executa)
    dono = criar_dono()
    _enfileirar(fabrica, relogio, dono, payload={"texto": TEXTO_RECONHECIVEL})
    relogio.avancar(seconds=1)
    _enfileirar(fabrica, relogio, dono, payload={"falha": True, "texto": TEXTO_RECONHECIVEL})

    # Act
    executor.run_once()
    executor.run_once()

    # Assert
    logs = " ".join(r.getMessage() for r in caplog.records if r.name == "saudia.jobs")
    assert "status=succeeded" in logs and "status=failed" in logs
    assert TEXTO_RECONHECIVEL not in logs


def test_deveria_executar_a_tarefa_em_um_runner_novo_quando_o_processo_reinicia(
    fabrica: sessionmaker[Session],
    registro: JobRegistry,
    relogio: RelogioFalso,
    criar_dono: CriarDono,
) -> None:
    # Arrange
    registro.register("exemplo", lambda sessao, job: {"ok": True})
    dono = criar_dono()
    job_id = _enfileirar(fabrica, relogio, dono)
    antes = _estado(fabrica, dono, job_id).status
    runner_novo = JobRunner(fabrica, registro, clock=relogio)  # simula o reinício do worker

    # Act
    runner_novo.run_once()

    # Assert
    assert antes == "pending"
    assert _estado(fabrica, dono, job_id).status == "succeeded"


def test_deveria_falhar_por_tentativas_esgotadas_quando_a_reserva_vence_alem_do_limite(
    fabrica: sessionmaker[Session],
    registro: JobRegistry,
    executor: JobRunner,
    relogio: RelogioFalso,
    criar_dono: CriarDono,
) -> None:
    # Arrange
    chamadas = {"n": 0}

    def nunca_deveria_rodar(sessao: Session, job: Job) -> None:
        chamadas["n"] += 1

    registro.register("exemplo", nunca_deveria_rodar)
    dono = criar_dono()
    job_id = _enfileirar(fabrica, relogio, dono, max_attempts=1)
    for _ in range(2):  # dois workers reservam e somem; a segunda reserva passa do limite
        with fabrica() as sessao:
            JobRepository(sessao).claim_next(relogio(), 300)
            sessao.commit()
        relogio.avancar(seconds=301)

    # Act
    executor.run_once()

    # Assert
    job = _estado(fabrica, dono, job_id)
    assert (job.status, job.error_code) == ("failed", "attempts_exhausted")
    assert chamadas["n"] == 0
