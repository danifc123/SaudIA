"""Leitura de PDFs gerados nos testes, com o pypdfium2."""

from dataclasses import dataclass
from typing import Any

import pypdfium2 as pdfium
from PIL import Image

Caixa = tuple[float, float, float, float]


@dataclass(frozen=True)
class PaginaPdf:
    """Uma página lida: tamanho em pt, texto e caixa (esq., baixo, dir., topo) dos caracteres."""

    largura: float
    altura: float
    texto: str
    primeiro: Caixa | None
    ultimo: Caixa | None


def ler_pdf(dados: bytes) -> list[PaginaPdf]:
    """Lê todas as páginas do PDF. Levanta erro se o arquivo não for um PDF válido."""
    documento = pdfium.PdfDocument(dados)
    paginas = []
    for indice in range(len(documento)):
        pagina = documento[indice]
        texto_pagina = pagina.get_textpage()
        visiveis = _indices_visiveis(texto_pagina)
        largura, altura = pagina.get_size()
        paginas.append(
            PaginaPdf(
                largura=largura,
                altura=altura,
                texto=texto_pagina.get_text_range(),
                primeiro=_caixa(texto_pagina, visiveis[0]) if visiveis else None,
                ultimo=_caixa(texto_pagina, visiveis[-1]) if visiveis else None,
            )
        )
    return paginas


def _indices_visiveis(texto_pagina: Any) -> list[int]:
    """Posições dos caracteres que não são espaço em branco."""
    total = texto_pagina.count_chars()
    return [i for i in range(total) if not texto_pagina.get_text_range(i, 1).isspace()]


def _caixa(texto_pagina: Any, indice: int) -> Caixa:
    esquerda, baixo, direita, topo = texto_pagina.get_charbox(indice)
    return (float(esquerda), float(baixo), float(direita), float(topo))


def renderizar(dados: bytes, pagina: int = 0) -> Image.Image:
    """Renderiza a página em 72 dpi (1 pixel = 1 pt) para conferir cores e linhas."""
    imagem: Image.Image = pdfium.PdfDocument(dados)[pagina].render(scale=1).to_pil()
    return imagem.convert("RGB")
