"""Monta o texto de entrada da geração a partir dos arquivos confirmados, um por vez.

Cada arquivo é baixado, tem o texto extraído e os bytes descartados antes do próximo. O texto
entra arquivo a arquivo, na ordem confirmada, sem cortar nenhum ao meio. Nada é gravado ou
registrado aqui; o resultado de cada arquivo (usado ou motivo da exclusão) vai para o laudo.
"""

import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from app.modules.integrations.services.drive_connection_service import (
    DriveError,
    DriveFileTooLargeError,
    DriveFolderNotFoundError,
)
from app.modules.integrations.services.drive_file_service import (
    DriveFileNotFoundError,
    PatientFile,
)
from app.modules.reports.services.text_extraction import ExcludedFileError, extract_text

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_TOTAL_CHARS = 120_000

NOT_FOUND = "not_found"
TEXT_LIMIT = "text_limit"
TOO_LARGE = "too_large"
UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class FileOutcome:
    """Situação de um arquivo confirmado: usado, ou o motivo de não ter sido usado."""

    file_id: uuid.UUID
    name: str
    used: bool
    reason: str | None


@dataclass(frozen=True)
class Corpus:
    """Textos aproveitados (na ordem confirmada) e a situação de todos os arquivos."""

    texts: tuple[str, ...]
    outcomes: tuple[FileOutcome, ...]


class NoUsableFilesError(Exception):
    """Nenhum arquivo confirmado rendeu texto. Leva a situação de cada um."""

    def __init__(self, outcomes: Sequence[FileOutcome]) -> None:
        super().__init__("no_usable_files")
        self.outcomes = tuple(outcomes)


def collect_corpus(
    files: Sequence[PatientFile],
    read_file: Callable[[uuid.UUID], bytes],
    *,
    max_chars: int = MAX_TOTAL_CHARS,
) -> Corpus:
    """Lê os arquivos na ordem dada e retorna os textos aproveitados com a trilha de cada um.

    `read_file` baixa um arquivo pelo id. Arquivo grande demais, ausente, ilegível, sem texto
    ou que estouraria `max_chars` é registrado como não usado; o mesmo vale para recusa
    permanente do Drive naquele arquivo; um arquivo menor depois ainda
    pode caber. Outros erros (Google fora do ar, token recusado) seguem para quem chamou.
    Levanta NoUsableFilesError se nada sobrar.
    """
    texts: list[str] = []
    outcomes: list[FileOutcome] = []
    remaining = max_chars
    for file in files:
        text, reason = _read_text(file, read_file)
        if text is not None and len(text) > remaining:
            text, reason = None, TEXT_LIMIT
        if text is not None:
            texts.append(text)
            remaining -= len(text)
        outcomes.append(FileOutcome(file.id, file.name, text is not None, reason))
    if not texts:
        raise NoUsableFilesError(outcomes)
    return Corpus(tuple(texts), tuple(outcomes))


def _read_text(
    file: PatientFile, read_file: Callable[[uuid.UUID], bytes]
) -> tuple[str | None, str | None]:
    """Baixa e extrai o texto de um arquivo. Retorna (texto, None) ou (None, motivo)."""
    try:
        return extract_text(read_file(file.id)), None
    except DriveFileTooLargeError:
        return None, TOO_LARGE
    except (DriveFileNotFoundError, DriveFolderNotFoundError):  # do índice ou do Drive
        return None, NOT_FOUND
    except ExcludedFileError as excluded:
        return None, excluded.reason
    except DriveError as erro:
        if erro.retryable:
            raise  # instabilidade do Google: repetir a tarefa pode resolver
        return None, UNAVAILABLE  # recusa permanente desse arquivo (ex.: sem permissão)
