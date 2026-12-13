"""Validação e renderização do PDF do modelo (PDFium). Não registra nada do conteúdo."""

import io
from typing import Literal

import pypdfium2 as pdfium

MAX_PDF_BYTES = 10 * 1024 * 1024
MAX_PAGES = 10
RENDER_SCALE = 1.4  # ~100 dpi: legível para a IA sem inflar o custo
PDF_HEADER = b"%PDF-"

Reason = Literal["not_pdf", "too_large", "too_many_pages", "unreadable"]


class InvalidPdfError(ValueError):
    """O arquivo não serve como modelo. `reason` é um código fixo, sem conteúdo."""

    def __init__(self, reason: Reason) -> None:
        super().__init__(reason)
        self.reason = reason


def inspect_pdf(data: bytes) -> int:
    """Confere que é um PDF legível dentro dos limites. Retorna o número de páginas.

    Levanta InvalidPdfError. Só abre o documento; não renderiza.
    """
    if len(data) > MAX_PDF_BYTES:
        raise InvalidPdfError("too_large")
    if not data.startswith(PDF_HEADER):
        raise InvalidPdfError("not_pdf")
    document = _open(data)
    try:
        pages = len(document)
    finally:
        document.close()
    if pages == 0:
        raise InvalidPdfError("unreadable")
    if pages > MAX_PAGES:
        raise InvalidPdfError("too_many_pages")
    return pages


def render_pages(data: bytes) -> list[bytes]:
    """Renderiza cada página em PNG. Retorna a lista de imagens; levanta InvalidPdfError."""
    document = _open(data)
    try:
        images: list[bytes] = []
        for index in range(min(len(document), MAX_PAGES)):
            buffer = io.BytesIO()
            document[index].render(scale=RENDER_SCALE).to_pil().save(buffer, format="PNG")
            images.append(buffer.getvalue())
        return images
    except pdfium.PdfiumError:
        raise InvalidPdfError("unreadable") from None
    finally:
        document.close()


def _open(data: bytes) -> pdfium.PdfDocument:
    """Abre o PDF. Retorna o documento; levanta InvalidPdfError se estiver corrompido."""
    try:
        return pdfium.PdfDocument(data)
    except (pdfium.PdfiumError, ValueError, RuntimeError):
        raise InvalidPdfError("unreadable") from None
