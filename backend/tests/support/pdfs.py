"""PDFs fictícios gerados nos testes (páginas em branco), sem nenhum dado real."""

import io

import pypdfium2 as pdfium


def gerar_pdf(paginas: int = 1) -> bytes:
    """Gera um PDF válido com `paginas` páginas em branco. Retorna os bytes."""
    documento = pdfium.PdfDocument.new()
    for _ in range(paginas):
        documento.new_page(595, 842)
    saida = io.BytesIO()
    documento.save(saida)
    documento.close()
    return saida.getvalue()
