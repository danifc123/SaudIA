import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

from tests.support.pdfs import gerar_pdf_com_imagens, gerar_pdf_com_texto, gerar_pdf_escaneado


def test_deveria_gerar_pdf_com_camada_de_texto_legivel_pelo_pdfium() -> None:
    # Arrange
    pdf = gerar_pdf_com_texto(["Avaliação fictícia (teste)\nSegunda linha", "Página dois"])

    # Act
    documento = pdfium.PdfDocument(pdf)
    textos = [documento[i].get_textpage().get_text_range() for i in range(len(documento))]

    # Assert
    assert len(documento) == 2
    assert "Avaliação fictícia (teste)" in textos[0] and "Segunda linha" in textos[0]
    assert "Página dois" in textos[1]


def test_deveria_gerar_pdf_escaneado_sem_texto_e_com_o_numero_de_paginas_pedido() -> None:
    # Arrange
    pdf = gerar_pdf_escaneado(paginas=3)

    # Act
    documento = pdfium.PdfDocument(pdf)
    textos = [documento[i].get_textpage().get_text_range().strip() for i in range(len(documento))]

    # Assert
    assert len(documento) == 3
    assert textos == ["", "", ""]


def test_deveria_gerar_pdf_com_imagens_nas_posicoes_e_tamanhos_pedidos() -> None:
    # Arrange
    pdf = gerar_pdf_com_imagens([(50, 700, 120, 60), (400, 100, 80, 80)], lado_px=64)

    # Act
    pagina = pdfium.PdfDocument(pdf)[0]
    imagens = list(pagina.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE]))
    posicoes = sorted(tuple(round(v) for v in imagem.get_bounds()) for imagem in imagens)

    # Assert
    assert len(imagens) == 2
    assert posicoes == [(50, 700, 170, 760), (400, 100, 480, 180)]
    assert all(imagem.get_px_size() == (64, 64) for imagem in imagens)


def test_deveria_obter_o_bitmap_da_imagem_embutida_com_o_tamanho_em_pixels() -> None:
    # Arrange
    pdf = gerar_pdf_com_imagens([(50, 700, 120, 60)], lado_px=64)
    pagina = pdfium.PdfDocument(pdf)[0]
    imagem = next(iter(pagina.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE])))

    # Act
    figura = imagem.get_bitmap().to_pil()

    # Assert
    assert figura.size == (64, 64)
