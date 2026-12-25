"""Extração das imagens raster embutidas no PDF original do modelo."""

import io

import pypdfium2 as pdfium
import pytest
from PIL import Image

from app.modules.templates.services import pdf_images
from app.modules.templates.services.images import InvalidImageError
from app.modules.templates.services.pdf import InvalidPdfError
from app.modules.templates.services.pdf_images import MAX_EXTRACTED, extract_images
from tests.support.pdfs import gerar_pdf_com_imagens, gerar_pdf_com_texto


def _pdf_com_logo_transparente() -> bytes:
    """PDF com um logo fictício: lado esquerdo opaco e lado direito transparente."""
    figura = Image.new("RGBA", (64, 64), (30, 90, 160, 0))
    for x in range(32):
        for y in range(64):
            figura.putpixel((x, y), (30, 90, 160, 255))
    documento = pdfium.PdfDocument.new()
    pagina = documento.new_page(595, 842)
    logo = pdfium.PdfImage.new(documento)
    logo.set_bitmap(pdfium.PdfBitmap.from_pil(figura))
    logo.set_matrix(pdfium.PdfMatrix().scale(120, 60).translate(50, 740))
    pagina.insert_obj(logo)
    pagina.gen_content()
    saida = io.BytesIO()
    documento.save(saida)
    return saida.getvalue()


# region O que é extraído
def test_deveria_extrair_o_logo_do_topo_da_pagina_como_png_com_a_posicao() -> None:
    # Arrange
    pdf = gerar_pdf_com_imagens([(50, 740, 100, 50)], lado_px=64)

    # Act
    imagens = extract_images(pdf)

    # Assert
    assert len(imagens) == 1
    assert imagens[0].image.mime == "image/png"
    assert imagens[0].page == 0
    assert tuple(round(v) for v in imagens[0].box) == (50, 740, 150, 790)


def test_deveria_preservar_a_transparencia_do_logo() -> None:
    # Arrange
    pdf = _pdf_com_logo_transparente()

    # Act
    logo = extract_images(pdf)[0].image

    # Assert
    figura = Image.open(io.BytesIO(logo.data)).convert("RGBA")
    assert figura.getpixel((5, 5))[3] == 255
    assert figura.getpixel((figura.width - 5, 5))[3] == 0


def test_deveria_ordenar_de_cima_para_baixo_e_da_esquerda_para_a_direita() -> None:
    # Arrange
    pdf = gerar_pdf_com_imagens(
        [(50, 300, 60, 40), (400, 740, 60, 40), (50, 740, 60, 40)], lado_px=64
    )

    # Act
    caixas = [tuple(round(v) for v in i.box[:2]) for i in extract_images(pdf)]

    # Assert
    assert caixas == [(50, 740), (400, 740), (50, 300)]


def test_deveria_devolver_lista_vazia_quando_o_pdf_nao_tem_imagens() -> None:
    # Arrange
    pdf = gerar_pdf_com_texto(["Modelo fictício sem imagens"])

    # Act
    imagens = extract_images(pdf)

    # Assert
    assert imagens == []


# endregion


# region O que é ignorado
def test_deveria_ignorar_imagem_que_cobre_a_pagina_quase_inteira() -> None:
    # Arrange
    pdf = gerar_pdf_com_imagens([(0, 0, 595, 842), (50, 740, 100, 50)], lado_px=64)

    # Act
    imagens = extract_images(pdf)

    # Assert
    assert len(imagens) == 1
    assert tuple(round(v) for v in imagens[0].box) == (50, 740, 150, 790)


def test_deveria_ignorar_imagem_com_menos_de_24_pixels_de_lado() -> None:
    # Arrange
    pdf = gerar_pdf_com_imagens([(50, 740, 100, 50)], lado_px=16)

    # Act
    imagens = extract_images(pdf)

    # Assert
    assert imagens == []


def test_deveria_guardar_no_maximo_dez_imagens() -> None:
    # Arrange
    posicoes = [(20 + 40 * i, 700, 30, 30) for i in range(MAX_EXTRACTED + 2)]
    pdf = gerar_pdf_com_imagens(posicoes, lado_px=64)

    # Act
    imagens = extract_images(pdf)

    # Assert
    assert len(imagens) == MAX_EXTRACTED


def test_deveria_pular_so_a_imagem_recusada_pela_validacao_e_seguir_com_as_outras(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    pdf = gerar_pdf_com_imagens([(50, 740, 60, 40), (400, 740, 60, 40)], lado_px=64)
    original = pdf_images.normalize_image
    chamadas = {"n": 0}

    def recusa_a_primeira(data: bytes):  # type: ignore[no-untyped-def]
        chamadas["n"] += 1
        if chamadas["n"] == 1:
            raise InvalidImageError("too_large")
        return original(data)

    monkeypatch.setattr(pdf_images, "normalize_image", recusa_a_primeira)

    # Act
    imagens = extract_images(pdf)

    # Assert
    assert len(imagens) == 1
    assert tuple(round(v) for v in imagens[0].box[:2]) == (400, 740)


# endregion


def test_deveria_levantar_pdf_invalido_quando_o_arquivo_esta_corrompido() -> None:
    # Arrange
    pdf = b"%PDF-1.4\nlixo que nao e um pdf valido"

    # Act
    with pytest.raises(InvalidPdfError) as erro:
        extract_images(pdf)

    # Assert
    assert erro.value.reason == "unreadable"
