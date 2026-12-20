import pytest

from app.modules.reports.services.text_extraction import ExcludedFileError, extract_text
from tests.support.pdfs import gerar_pdf, gerar_pdf_com_texto, gerar_pdf_escaneado

PARAGRAFO = "Relato fictício da sessão: a criança manteve a atenção durante a atividade proposta."


def test_deveria_extrair_o_texto_de_todas_as_paginas_na_ordem() -> None:
    # Arrange
    pdf = gerar_pdf_com_texto([f"Primeira página. {PARAGRAFO}", f"Segunda página. {PARAGRAFO}"])

    # Act
    texto = extract_text(pdf)

    # Assert
    assert texto.index("Primeira página") < texto.index("Segunda página")
    assert "criança" in texto


def test_deveria_normalizar_espacos_e_linhas_em_branco() -> None:
    # Arrange
    pdf = gerar_pdf_com_texto([f"Linha   com    espaços\n\n\n\n{PARAGRAFO}"])

    # Act
    texto = extract_text(pdf)

    # Assert
    assert "Linha com espaços" in texto
    assert "  " not in texto and "\n\n\n" not in texto


@pytest.mark.parametrize(
    ("pdf", "motivo"),
    [
        (gerar_pdf_escaneado(), "no_text"),
        (gerar_pdf(), "no_text"),
        (gerar_pdf_com_texto(["Muito curto."]), "no_text"),
        (gerar_pdf_com_texto([PARAGRAFO] * 21), "too_many_pages"),
        (b"%PDF-1.4 corrompido", "unreadable"),
        (b"nao e um pdf", "unreadable"),
    ],
)
def test_deveria_excluir_o_arquivo_com_o_motivo_padronizado(pdf: bytes, motivo: str) -> None:
    # Arrange / Act
    with pytest.raises(ExcludedFileError) as erro:
        extract_text(pdf)

    # Assert
    assert erro.value.reason == motivo
    assert str(erro.value) == motivo


def test_deveria_aceitar_pdf_no_limite_de_vinte_paginas() -> None:
    # Arrange
    pdf = gerar_pdf_com_texto([PARAGRAFO] * 20)

    # Act
    texto = extract_text(pdf)

    # Assert
    assert texto.count("Relato fictício") == 20
