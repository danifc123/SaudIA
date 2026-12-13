import logging
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app

RAIZ_BACKEND = Path(__file__).resolve().parents[2]


class ColetorDeMensagens(logging.Handler):
    """Handler de teste que guarda as mensagens emitidas."""

    def __init__(self) -> None:
        super().__init__()
        self.mensagens: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.mensagens.append(record.getMessage())


def test_deveria_omitir_query_string_do_log_quando_requisicao_tiver_parametros() -> None:
    # Arrange
    cliente = TestClient(create_app())
    logger = logging.getLogger("saudia.access")
    coletor = ColetorDeMensagens()
    logger.addHandler(coletor)

    # Act
    try:
        cliente.get("/health?paciente=Maria+Exemplo")
    finally:
        logger.removeHandler(coletor)

    # Assert
    registros = " ".join(coletor.mensagens)
    assert "/health" in registros
    assert "Maria" not in registros


def test_deveria_emitir_log_de_acesso_em_info_quando_a_aplicacao_for_criada() -> None:
    # Arrange
    logging.getLogger("saudia.access").handlers.clear()
    logging.getLogger("saudia.access").setLevel(logging.NOTSET)

    # Act
    create_app()

    # Assert
    logger = logging.getLogger("saudia.access")
    assert logger.isEnabledFor(logging.INFO)
    assert logger.handlers


def test_deveria_desativar_o_log_de_acesso_padrao_do_uvicorn_no_dockerfile() -> None:
    # Arrange
    dockerfile = (RAIZ_BACKEND / "Dockerfile").read_text(encoding="utf-8")

    # Act
    comando = next(linha for linha in dockerfile.splitlines() if linha.startswith("CMD"))

    # Assert
    assert "--no-access-log" in comando
