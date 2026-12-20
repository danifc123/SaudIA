"""Processo worker: consome a fila de tarefas em segundo plano (`python -m app.worker`)."""

import logging
import signal
import threading
from types import FrameType

import app.modules.identity.models  # noqa: F401  # registra users para a FK de jobs
from app.config import Settings
from app.database import get_session_factory
from app.dependencies import get_settings
from app.modules.integrations.services.sync_job import register as register_drive_sync
from app.modules.reports.services.generate_job import register as register_report_generation
from app.modules.templates.services.import_job import register as register_template_import
from app.shared.jobs.handlers import build_registry
from app.shared.jobs.registry import JobRegistry
from app.shared.jobs.runner import JobRunner

logger = logging.getLogger("saudia.jobs")


def build_worker_registry(settings: Settings) -> JobRegistry:
    """Monta o registro de executores: os embutidos e os dos módulos. Retorna o JobRegistry."""
    registry = build_registry()
    register_template_import(
        registry, settings.encryption_key, allow_fake=not settings.is_production
    )
    # Sem o Drive configurado a geração ainda é registrada e falha com `drive_not_connected`,
    # em vez de deixar o laudo "gerando" para sempre sem executor.
    register_report_generation(registry, settings)
    if settings.google_drive_configured:  # sem o app OAuth não há sincronização possível
        register_drive_sync(registry, settings)
    return registry


def run(stop: threading.Event) -> None:
    """Processa tarefas até `stop` ser acionado; dorme só quando a fila está vazia."""
    settings = get_settings()
    runner = JobRunner(
        get_session_factory(),
        build_worker_registry(settings),
        lock_seconds=settings.job_lock_seconds,
        backoff_seconds=settings.job_backoff_seconds,
    )
    logger.info("worker started")
    while not stop.is_set():
        try:
            worked = runner.run_once()
        except Exception as erro:  # banco fora do ar não derruba o worker; só o tipo é logado
            logger.error("worker error_type=%s", type(erro).__name__)
            worked = False
        if not worked:
            stop.wait(settings.job_poll_seconds)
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
