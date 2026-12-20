"""Extração de texto dos PDFs do paciente (PDFium), só em memória e sem registrar conteúdo.

Escaneados (sem camada de texto) não são lidos: não há OCR. O arquivo que não serve vira
`ExcludedFileError` com um motivo fixo, que o laudo registra como "não usado".
"""

import re

import pypdfium2 as pdfium

MAX_PAGES = 20
MIN_USEFUL_CHARS = 50  # abaixo disso o PDF é tratado como sem texto (ex.: só um carimbo)

NO_TEXT = "no_text"
TOO_MANY_PAGES = "too_many_pages"
UNREADABLE = "unreadable"

_BLANK_LINES = re.compile(r"\n{3,}")
_SPACES = re.compile(r"[^\S\n]+")


class ExcludedFileError(Exception):
    """O arquivo não pode ser usado na geração. A mensagem é só o motivo padronizado."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def extract_text(data: bytes) -> str:
    """Retorna o texto do PDF com espaços e linhas em branco normalizados.

    Levanta ExcludedFileError: `unreadable` (corrompido ou protegido), `too_many_pages`
    (mais de 20) ou `no_text` (menos de 50 caracteres úteis).
    """
    try:
        document = pdfium.PdfDocument(data)
    except (pdfium.PdfiumError, ValueError, RuntimeError):
        raise ExcludedFileError(UNREADABLE) from None
    try:
        if len(document) > MAX_PAGES:
            raise ExcludedFileError(TOO_MANY_PAGES)
        text = _normalize("\n".join(_page_texts(document)))
    except pdfium.PdfiumError:
        raise ExcludedFileError(UNREADABLE) from None
    finally:
        document.close()
    if sum(1 for char in text if char.isalnum()) < MIN_USEFUL_CHARS:
        raise ExcludedFileError(NO_TEXT)
    return text


def _page_texts(document: pdfium.PdfDocument) -> list[str]:
    """Texto bruto de cada página, na ordem do documento."""
    texts: list[str] = []
    for page in document:
        textpage = page.get_textpage()
        texts.append(textpage.get_text_range())
        textpage.close()
        page.close()
    return texts


def _normalize(text: str) -> str:
    """Troca quebras do Windows, junta espaços repetidos e limita as linhas em branco."""
    unified = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = (_SPACES.sub(" ", line).strip() for line in unified.split("\n"))
    return _BLANK_LINES.sub("\n\n", "\n".join(lines)).strip()
