"""Validação e recodificação das imagens do modelo (Pillow). Nunca registra o conteúdo.

O formato é reconhecido pelo conteúdo, não pelo nome nem pelo tipo informado. A imagem aceita é
regravada do zero, o que remove EXIF, localização, textos embutidos e perfis de cor.
"""

import io
from dataclasses import dataclass
from typing import Literal

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_IMAGE_BYTES = 2 * 1024 * 1024
MAX_SIDE_PX = 4000
JPEG_QUALITY = 92

Reason = Literal["not_image", "too_large", "too_many_pixels"]
Mime = Literal["image/png", "image/jpeg"]


class InvalidImageError(ValueError):
    """A imagem não serve. `reason` é um código fixo, sem conteúdo do arquivo."""

    def __init__(self, reason: Reason) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class NormalizedImage:
    """Imagem já validada e regravada, pronta para guardar."""

    data: bytes
    mime: Mime
    width_px: int
    height_px: int


def normalize_image(data: bytes) -> NormalizedImage:
    """Valida e regrava uma imagem PNG ou JPEG. Retorna a imagem limpa.

    Levanta InvalidImageError (`too_large`, `not_image` ou `too_many_pixels`). As dimensões são
    lidas do cabeçalho e conferidas antes de decodificar, para barrar bomba de descompressão.
    """
    if len(data) > MAX_IMAGE_BYTES:
        raise InvalidImageError("too_large")
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ("PNG", "JPEG"):
                raise InvalidImageError("not_image")
            if max(image.size) > MAX_SIDE_PX:
                raise InvalidImageError("too_many_pixels")
            image.seek(0)  # PNG animado: só o primeiro quadro
            image.load()
            return _rewrite(image)
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError):
        raise InvalidImageError("not_image") from None


def _rewrite(image: Image.Image) -> NormalizedImage:
    """Regrava a imagem sem metadados, respeitando a orientação do EXIF. Retorna a imagem limpa."""
    is_jpeg = image.format == "JPEG"
    upright = ImageOps.exif_transpose(image)
    clean = _simple_mode(upright, is_jpeg)
    clean.info.clear()
    buffer = io.BytesIO()
    if is_jpeg:
        clean.save(buffer, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        mime: Mime = "image/jpeg"
    else:
        clean.save(buffer, format="PNG", optimize=True)
        mime = "image/png"
    width, height = clean.size
    return NormalizedImage(buffer.getvalue(), mime, width, height)


def _simple_mode(image: Image.Image, is_jpeg: bool) -> Image.Image:
    """Converte para um modo que o formato de saída grava (preserva a transparência do PNG)."""
    if is_jpeg:
        return image if image.mode in ("L", "RGB") else image.convert("RGB")
    if image.mode in ("1", "L", "LA", "RGB", "RGBA"):
        return image.copy()
    has_alpha = "A" in image.mode or "transparency" in image.info
    return image.convert("RGBA" if has_alpha else "RGB")
