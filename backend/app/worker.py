"""Processo worker: consome a fila de tarefas em segundo plano (`python -m app.worker`)."""

import logging
import signal
import threading
from types import FrameType

import app.modules.identity.models  # noqa: F401  # registra users para a FK de jobs
from app.database import get_session_factory
from app.shared.jobs.handlers import build_registry
from app.shared.jobs.runner import JobRunner

logger = logging.getLogger("saudia.jobs")

POLL_SECONDS = 2.0


def run(stop: threading.Event, poll_seconds: float = POLL_SECONDS) -> None:
    """Processa tarefas até `stop` ser acionado; dorme só quando a fila está vazia."""
    runner = JobRunner(get_session_factory(), build_registry())
    logger.info("worker started")
    while not stop.is_set():
        try:
            worked = runner.run_once()
        except Exception as erro:  # banco fora do ar não derruba o worker; só o tipo é logado
            logger.error("worker error_type=%s", type(erro).__name__)
            worked = False
        if not worked:
            stop.wait(poll_seconds)
    logger.info("worker stopped")


def main() -> None:
    """Liga o log, trata SIGTERM/SIGINT para encerrar limpo e inicia o laço."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    stop = threading.Event()

    def _stop(signum: int, frame: FrameType | None) -> None:
        stop.set()

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    run(stop)


if __name__ == "__main__":
    main()
