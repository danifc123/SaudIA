import pytest

from app.modules.integrations.services.file_names import ParsedFileName, parse_file_name


@pytest.mark.parametrize(
    ("arquivo", "esperado"),
    [
        ("Maria Exemplo - 0123.pdf", ParsedFileName("Maria Exemplo", "0123")),
        ("Maria Exemplo.pdf", ParsedFileName("Maria Exemplo", None)),
        ("MARIA EXEMPLO.PDF", ParsedFileName("MARIA EXEMPLO", None)),
        ("  Maria   Exemplo  -  0123 .pdf", ParsedFileName("Maria Exemplo", "0123")),
    ],
)
def test_deveria_extrair_nome_e_numero_opcional_do_arquivo_no_padrao(
    arquivo: str, esperado: ParsedFileName
) -> None:
    # Arrange: nome do arquivo da parametrização

    # Act
    resultado = parse_file_name(arquivo)

    # Assert
    assert resultado == esperado


def test_deveria_dividir_so_no_ultimo_separador_e_manter_sufixo_nao_numerico_no_nome() -> None:
    # Arrange
    com_numero = "Ana - Clara Fictícia - 77.pdf"
    sem_numero = "Ana - Clara Fictícia.pdf"

    # Act
    r_com = parse_file_name(com_numero)
    r_sem = parse_file_name(sem_numero)

    # Assert
    assert r_com == ParsedFileName("Ana - Clara Fictícia", "77")
    assert r_sem == ParsedFileName("Ana - Clara Fictícia", None)


@pytest.mark.parametrize("arquivo", ["", ".pdf", " - 0123.pdf", "Maria Exemplo", "Maria.docx"])
def test_deveria_recusar_nome_vazio_ou_sem_extensao_pdf(arquivo: str) -> None:
    # Arrange: nome inválido da parametrização

    # Act
    resultado = parse_file_name(arquivo)

    # Assert
    assert resultado is None
