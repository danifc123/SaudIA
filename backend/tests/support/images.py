"""Imagens fictícias geradas nos testes (PNG e JPEG), sem dado real."""

import io

from PIL import Image


def gerar_png(
    largura: int = 40, altura: int = 20, cor: tuple[int, int, int] = (30, 90, 160)
) -> bytes:
    """Gera um PNG liso fictício. Retorna os bytes."""
    saida = io.BytesIO()
    Image.new("RGB", (largura, altura), cor).save(saida, format="PNG")
    return saida.getvalue()


def gerar_jpeg(
    largura: int = 40, altura: int = 20, cor: tuple[int, int, int] = (200, 20, 20)
) -> bytes:
    """Gera um JPEG liso fictício. Retorna os bytes."""
    saida = io.BytesIO()
    Image.new("RGB", (largura, altura), cor).save(saida, format="JPEG")
    return saida.getvalue()
