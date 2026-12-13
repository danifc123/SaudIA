import subprocess
import sys
import threading
from typing import Any

import pytest

from app import worker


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
    monkeypatch.setattr(worker, "get_session_factory", lambda: None)
    monkeypatch.setattr(worker, "JobRunner", lambda *a, **k: runner)

    # Act
    worker.run(parar, poll_seconds=0)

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
