import subprocess
import sys
import threading
from typing import Any

import pytest

from app import worker
from app.config import Settings


def _config(**extra: Any) -> Settings:
    return Settings(
        database_url="postgresql+psycopg://ficticio",
        jwt_secret="x" * 40,
        encryption_key="y" * 44,
        **extra,
    )


class _RunnerFalso:
    def __init__(self, respostas: list[Any], stop: threading.Event) -> None:
        self._respostas = respostas
        self._stop = stop
        self.chamadas = 0

    def run_once(self) -> bool:
        self.chamadas += 1
        if self.chamadas >= len(self._respostas):
            self._stop.set()
        resposta = self._respostas[self.chamadas - 1]
        if isinstance(resposta, Exception):
            raise resposta
        return bool(resposta)


def test_deveria_continuar_e_encerrar_limpo_quando_o_banco_falha_durante_o_laco(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    parar = threading.Event()
    runner = _RunnerFalso([True, RuntimeError("conteudo-ficticio"), False], parar)
    monkeypatch.setattr(worker, "get_settings", lambda: _config(job_poll_seconds=0))
    monkeypatch.setattr(worker, "get_session_factory", lambda: None)
    monkeypatch.setattr(worker, "JobRunner", lambda *a, **k: runner)

    # Act
    worker.run(parar)

    # Assert
    assert runner.chamadas == 3


def test_deveria_registrar_todos_os_modelos_ao_importar_o_worker_isolado() -> None:
    # Arrange
    codigo = (
        "import app.worker; from app.database import Base;"
        " assert 'users' in Base.metadata.tables, 'users ausente'"
    )

    # Act
    resultado = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True)

    # Assert
    assert resultado.returncode == 0, resultado.stderr


def test_deveria_montar_o_runner_com_os_parametros_da_configuracao(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    recebidos: dict[str, Any] = {}
    parar = threading.Event()
    parar.set()
    config = _config(job_lock_seconds=60, job_backoff_seconds=5, job_poll_seconds=0.5)
    monkeypatch.setattr(worker, "get_settings", lambda: config)
    monkeypatch.setattr(worker, "get_session_factory", lambda: None)
    monkeypatch.setattr(worker, "JobRunner", lambda *a, **k: recebidos.update(k) or None)

    # Act
    worker.run(parar)

    # Assert
    assert recebidos["lock_seconds"] == 60 and recebidos["backoff_seconds"] == 5


def test_deveria_registrar_o_executor_de_importacao_de_modelos_no_registro_do_worker() -> None:
    # Arrange
    config = _config()

    # Act
    registro = worker.build_worker_registry(config)

    # Assert
    assert registro.handler_for("template.import") is not None
    assert registro.handler_for("noop") is not None


def test_deveria_registrar_a_sincronizacao_do_drive_quando_o_google_esta_configurado() -> None:
    # Arrange
    config = _config(
        google_client_id="id-ficticio",
        google_client_secret="segredo-ficticio",
        google_redirect_uri="http://localhost/cb",
    )

    # Act
    registro = worker.build_worker_registry(config)

    # Assert
    assert registro.handler_for("drive.sync") is not None


def test_deveria_nao_registrar_a_sincronizacao_do_drive_sem_configuracao_do_google() -> None:
    # Arrange
    config = _config()

    # Act
    registro = worker.build_worker_registry(config)

    # Assert
    assert registro.handler_for("drive.sync") is None


def test_deveria_registrar_a_geracao_de_laudos_com_e_sem_o_google_configurado() -> None:
    # Arrange
    com_google = _config(
        google_client_id="id-ficticio",
        google_client_secret="segredo-ficticio",
        google_redirect_uri="http://localhost/cb",
    )

    # Act
    registro_com = worker.build_worker_registry(com_google)
    registro_sem = worker.build_worker_registry(_config())

    # Assert
    assert registro_com.handler_for("report.generate") is not None
    assert registro_sem.handler_for("report.generate") is not None  # falha com drive_not_connected
