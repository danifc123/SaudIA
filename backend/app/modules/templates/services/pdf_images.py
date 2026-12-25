"""Extração das imagens raster embutidas no PDF original do modelo (PDFium).

Serve para trazer o logo do modelo na importação. Nunca registra o conteúdo; imagem que não
passa na validação é pulada, sem derrubar a extração das outras.
"""

import io
from dataclasses import dataclass

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

from app.modules.templates.services.images import (
    InvalidImageError,
    NormalizedImage,
    normalize_image,
)
from app.modules.templates.services.pdf import MAX_PAGES, InvalidPdfError

MAX_EXTRACTED = 10
MIN_SIDE_PX = 24  # abaixo disso é ponto de marcador ou ícone, não logo
MAX_PAGE_COVERAGE = 0.8  # acima disso é página escaneada ou fundo


@dataclass(frozen=True)
class ExtractedImage:
    """Imagem extraída: arquivo limpo, página (de 0) e caixa (esq., baixo, dir., topo) em pt."""

    image: NormalizedImage
    page: int
    box: tuple[float, float, float, float]


def extract_images(pdf: bytes) -> list[ExtractedImage]:
    """Extrai as imagens do PDF em ordem de leitura. Retorna a lista (vazia se não houver).

    Ignora imagem pequena demais e a que cobre quase toda a página. Mantém a transparência.
    Levanta InvalidPdfError se o PDF não puder ser lido.
    """
    try:
        document = pdfium.PdfDocument(pdf)
    except pdfium.PdfiumError:
        raise InvalidPdfError("unreadable") from None
    try:
        found = [
            extracted
            for index in range(min(len(document), MAX_PAGES))
            for extracted in _from_page(document[index], index)
        ]
    except pdfium.PdfiumError:
        raise InvalidPdfError("unreadable") from None
    finally:
        document.close()
    found.sort(key=lambda e: (e.page, -round(e.box[3]), e.box[0]))
    return found[:MAX_EXTRACTED]


def _from_page(page: pdfium.PdfPage, index: int) -> list[ExtractedImage]:
    """Retorna as imagens aproveitáveis de uma página."""
    width, height = page.get_size()
    result: list[ExtractedImage] = []
    for obj in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE]):
        left, bottom, right, top = obj.get_bounds()
        covered = (right - left) * (top - bottom) / (width * height)
        if min(obj.get_px_size()) < MIN_SIDE_PX or covered > MAX_PAGE_COVERAGE:
            continue
        normalized = _normalize(obj)
        if normalized is not None:
            result.append(ExtractedImage(normalized, index, (left, bottom, right, top)))
    return result


def _normalize(obj: pdfium.PdfObject) -> NormalizedImage | None:
    """Converte o objeto de imagem em PNG limpo. Retorna None se a imagem não puder ser usada."""
    try:
        buffer = io.BytesIO()
        obj.get_bitmap(render=True).to_pil().save(buffer, format="PNG")
        return normalize_image(buffer.getvalue())
    except (InvalidImageError, pdfium.PdfiumError):
        return None
