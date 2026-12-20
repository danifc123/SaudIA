"""Leitura e gravação do conteúdo cifrado do laudo. Nada daqui vai para log."""

from app.modules.reports.models import Report
from app.modules.reports.schemas.content import ReportContent
from app.shared.crypto import DecryptionError, decrypt, encrypt


class ContentUnreadableError(Exception):
    """O conteúdo cifrado do laudo está ausente ou não pôde ser lido."""


def load_content(report: Report, key: str) -> ReportContent:
    """Descriptografa e valida o conteúdo do laudo. Levanta ContentUnreadableError."""
    if report.content_encrypted is None:
        raise ContentUnreadableError
    try:
        return ReportContent.model_validate_json(decrypt(report.content_encrypted, key))
    except (DecryptionError, ValueError):
        raise ContentUnreadableError from None


def store_content(report: Report, content: ReportContent, key: str) -> None:
    """Cifra o conteúdo e o coloca no laudo (a gravação fica a cargo de quem chama)."""
    report.content_encrypted = encrypt(content.model_dump_json(), key)
