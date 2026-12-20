"""PDFs fictícios gerados nos testes (em branco, com texto ou só imagem), sem dado real."""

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


def _montar_pdf(paginas: list[bytes]) -> bytes:
    """Monta um PDF mínimo com fonte e uma imagem disponíveis. Cada item é o conteúdo da página."""
    objetos: list[bytes] = []

    def novo(corpo: bytes) -> int:
        objetos.append(corpo)
        return len(objetos)

    novo(b"")  # 1: catálogo (preenchido no fim)
    novo(b"")  # 2: árvore de páginas (preenchida no fim)
    fonte = novo(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    )
    imagem = novo(
        b"<< /Type /XObject /Subtype /Image /Width 8 /Height 8 /ColorSpace /DeviceGray"
        b" /BitsPerComponent 8 /Length 64 >>\nstream\n" + bytes(range(0, 256, 4)) + b"\nendstream"
    )
    filhas: list[int] = []
    for conteudo in paginas:
        fluxo = novo(b"<< /Length %d >>\nstream\n" % len(conteudo) + conteudo + b"\nendstream")
        filhas.append(
            novo(
                b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents %d 0 R"
                b" /Resources << /Font << /F1 %d 0 R >> /XObject << /Im1 %d 0 R >> >> >>"
                % (fluxo, fonte, imagem)
            )
        )
    objetos[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    referencias = b" ".join(b"%d 0 R" % f for f in filhas)
    objetos[1] = b"<< /Type /Pages /Kids [" + referencias + b"] /Count %d >>" % len(filhas)

    saida = bytearray(b"%PDF-1.4\n")
    posicoes: list[int] = []
    for numero, corpo in enumerate(objetos, start=1):
        posicoes.append(len(saida))
        saida += b"%d 0 obj\n" % numero + corpo + b"\nendobj\n"
    inicio_xref = len(saida)
    saida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    for posicao in posicoes:
        saida += b"%010d 00000 n \n" % posicao
    saida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objetos) + 1,
        inicio_xref,
    )
    return bytes(saida)


def gerar_pdf_com_texto(paginas: list[str]) -> bytes:
    """Gera um PDF com texto selecionável: um texto fictício por página. Retorna os bytes."""
    montadas: list[bytes] = []
    for texto in paginas:
        linhas = []
        for linha in texto.split("\n"):
            seguro = linha.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(")
            linhas.append(b"(" + seguro.replace(b")", b"\\)") + b") Tj 0 -16 Td")
        montadas.append(b"BT /F1 12 Tf 50 800 Td " + b" ".join(linhas) + b" ET")
    return _montar_pdf(montadas)


def gerar_pdf_escaneado(paginas: int = 1) -> bytes:
    """Gera um PDF só com imagem (sem camada de texto), como um documento escaneado."""
    desenho = b"q 500 0 0 700 50 50 cm /Im1 Do Q"
    return _montar_pdf([desenho] * paginas)
