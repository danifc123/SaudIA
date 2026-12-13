import pytest

from app.modules.templates.services.pdf import (
    MAX_PAGES,
    MAX_PDF_BYTES,
    InvalidPdfError,
    inspect_pdf,
    render_pages,
)
from tests.support.pdfs import gerar_pdf


def test_deveria_contar_as_paginas_de_um_pdf_valido() -> None:
    # Arrange
    pdf = gerar_pdf(3)

    # Act
    paginas = inspect_pdf(pdf)

    # Assert
    assert paginas == 3


@pytest.mark.parametrize(
    "conteudo",
    [b"nao sou um pdf", b"", b"%PDF-1.4\ncorrompido sem estrutura", b"\x89PNG\r\n\x1a\n"],
)
def test_deveria_recusar_arquivo_que_nao_e_pdf_ou_esta_corrompido(conteudo: bytes) -> None:
    # Act e Assert
    with pytest.raises(InvalidPdfError):
        inspect_pdf(conteudo)


def test_deveria_recusar_pdf_acima_do_tamanho_maximo() -> None:
    # Arrange
    grande = b"%PDF-" + b"0" * MAX_PDF_BYTES

    # Act
    with pytest.raises(InvalidPdfError) as erro:
        inspect_pdf(grande)

    # Assert
    assert erro.value.reason == "too_large"


def test_deveria_recusar_pdf_com_mais_paginas_que_o_limite() -> None:
    # Arrange
    pdf = gerar_pdf(MAX_PAGES + 1)

    # Act
    with pytest.raises(InvalidPdfError) as erro:
        inspect_pdf(pdf)

    # Assert
    assert erro.value.reason == "too_many_pages"


def test_deveria_renderizar_uma_imagem_png_por_pagina() -> None:
    # Arrange
    pdf = gerar_pdf(2)

    # Act
    imagens = render_pages(pdf)

    # Assert
    assert len(imagens) == 2
    assert all(i.startswith(b"\x89PNG") for i in imagens)


def test_deveria_levantar_erro_de_pdf_ilegivel_ao_renderizar_arquivo_corrompido() -> None:
    # Act e Assert
    with pytest.raises(InvalidPdfError):
        render_pages(b"%PDF-1.4\ncorrompido")
