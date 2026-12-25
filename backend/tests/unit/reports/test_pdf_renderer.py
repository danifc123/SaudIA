"""Renderizador de PDF do laudo: página, texto, estilo, tabelas, imagens, cabeçalho e fontes."""

import logging
import re
import uuid
from typing import Any

import pytest

from app.modules.reports.services.pdf_renderer import render_pdf
from tests.support.estruturas import montar_estrutura
from tests.support.images import gerar_png
from tests.support.leitura_pdf import ler_pdf, renderizar

MM = 72 / 25.4  # pontos por milímetro


# region Página, margens e texto
def test_deveria_gerar_um_pdf_valido_com_a_pagina_a4_em_retrato() -> None:
    # Arrange
    estrutura = montar_estrutura()

    # Act
    pdf = render_pdf(estrutura, {"avaliacao": "Texto fictício"}, {})

    # Assert
    paginas = ler_pdf(pdf)
    assert pdf.startswith(b"%PDF-")
    assert len(paginas) == 1
    assert (round(paginas[0].largura), round(paginas[0].altura)) == (595, 842)


def test_deveria_gerar_a_pagina_letter_em_paisagem_quando_o_modelo_pede() -> None:
    # Arrange
    estrutura = montar_estrutura(page={"size": "Letter", "orientation": "landscape"})

    # Act
    paginas = ler_pdf(render_pdf(estrutura, {}, {}))

    # Assert
    assert (round(paginas[0].largura), round(paginas[0].altura)) == (792, 612)


def test_deveria_aplicar_a_margem_esquerda_do_modelo() -> None:
    # Arrange
    estrutura = montar_estrutura(page={"margins_mm": {"left": 40, "top": 30}})

    # Act
    paginas = ler_pdf(render_pdf(estrutura, {"avaliacao": "Texto fictício"}, {}))

    # Assert
    esquerda = paginas[0].primeiro[0]  # type: ignore[index]
    assert esquerda == pytest.approx(40 * MM, abs=3)


def test_deveria_trocar_o_marcador_pelo_valor_do_campo_e_nunca_mostrar_o_marcador() -> None:
    # Arrange
    estrutura = montar_estrutura()

    # Act
    texto = ler_pdf(render_pdf(estrutura, {"avaliacao": "Colaborou bem na avaliação."}, {}))[
        0
    ].texto

    # Assert
    assert "Colaborou bem na avaliação." in texto
    assert "{{" not in texto


def test_deveria_deixar_em_branco_o_campo_sem_valor_sem_escrever_none() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "text", "id": "parecer", "text": "Avaliação: {{avaliacao}}."}]
    )

    # Act
    texto = ler_pdf(render_pdf(estrutura, {"avaliacao": None}, {}))[0].texto

    # Assert
    assert "Avaliação: ." in texto
    assert "None" not in texto


def test_deveria_manter_os_blocos_na_ordem_da_estrutura() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [
            {"type": "heading", "id": "titulo", "text": "Laudo Terapêutico"},
            {"type": "text", "id": "parecer", "text": "{{avaliacao}}"},
            {"type": "text", "id": "fim", "text": "Fim do documento"},
        ]
    )

    # Act
    texto = ler_pdf(render_pdf(estrutura, {"avaliacao": "Corpo do parecer"}, {}))[0].texto

    # Assert
    assert texto.index("Laudo Terapêutico") < texto.index("Corpo do parecer")
    assert texto.index("Corpo do parecer") < texto.index("Fim do documento")


def test_deveria_quebrar_a_linha_onde_o_valor_tem_quebra() -> None:
    # Arrange
    estrutura = montar_estrutura()

    # Act
    texto = ler_pdf(render_pdf(estrutura, {"avaliacao": "linha um\nlinha dois"}, {}))[0].texto

    # Assert
    assert re.search(r"linha um\s*\r?\n\s*linha dois", texto)


def test_deveria_mostrar_como_texto_a_marcacao_que_vem_no_valor_do_campo() -> None:
    # Arrange
    estrutura = montar_estrutura()
    valor = '<font size="40">grande</font> <img src="file:///nada.png"/> A & B'

    # Act
    texto = ler_pdf(render_pdf(estrutura, {"avaliacao": valor}, {}))[0].texto

    # Assert
    assert '<font size="40">grande</font>' in texto
    assert '<img src="file:///nada.png"/>' in texto
    assert "A & B" in texto


def test_deveria_alinhar_o_texto_a_direita_quando_o_bloco_pede() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "text", "id": "parecer", "text": "Texto", "align": "right"}],
        fields=[],
    )

    # Act
    pagina = ler_pdf(render_pdf(estrutura, {}, {}))[0]

    # Assert
    direita = pagina.ultimo[2]  # type: ignore[index]
    assert direita == pytest.approx(pagina.largura - 20 * MM, abs=3)


def test_deveria_aplicar_o_espaco_antes_do_bloco() -> None:
    # Arrange
    sem = montar_estrutura([{"type": "text", "id": "a", "text": "Texto"}], fields=[])
    com = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Texto", "space_before_mm": 30}], fields=[]
    )

    # Act
    topo_sem = ler_pdf(render_pdf(sem, {}, {}))[0].primeiro[3]  # type: ignore[index]
    topo_com = ler_pdf(render_pdf(com, {}, {}))[0].primeiro[3]  # type: ignore[index]

    # Assert
    assert topo_sem - topo_com == pytest.approx(30 * MM, abs=3)


def test_deveria_usar_a_fonte_e_o_tamanho_do_estilo_nomeado_do_bloco() -> None:
    # Arrange
    pequeno = montar_estrutura([{"type": "text", "id": "a", "text": "Texto"}], fields=[])
    grande = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Texto", "font": "g"}],
        fields=[],
        styles={"fonts": {"g": {"family": "Arial", "size_pt": 30}}},
    )

    # Act
    altura_pequeno = _altura_do_primeiro(render_pdf(pequeno, {}, {}))
    altura_grande = _altura_do_primeiro(render_pdf(grande, {}, {}))

    # Assert
    assert altura_grande > altura_pequeno * 2


def _altura_do_primeiro(pdf: bytes) -> float:
    caixa: Any = ler_pdf(pdf)[0].primeiro
    return float(caixa[3] - caixa[1])


# endregion


# region Fundo, borda, preenchimento e divisória
def _cor(pdf: bytes, x_pt: float, y_pt: float) -> tuple[int, int, int]:
    """Cor do pixel (x, y) medido em pontos a partir do canto superior esquerdo da página."""
    pixel = renderizar(pdf).getpixel((round(x_pt), round(y_pt)))
    assert isinstance(pixel, tuple)
    return (int(pixel[0]), int(pixel[1]), int(pixel[2]))


def _quantos_vermelhos(pdf: bytes, colunas_pt: tuple[int, int] | None = None) -> int:
    imagem = renderizar(pdf)
    colunas = range(imagem.width) if colunas_pt is None else range(*colunas_pt)
    total = 0
    for x in colunas:
        for y in range(imagem.height):
            r, g, b = imagem.getpixel((x, y))  # type: ignore[misc]
            total += r > 200 and g < 60 and b < 60
    return total


def test_deveria_pintar_o_fundo_do_bloco() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Texto", "background": "#EEF2F7"}], fields=[]
    )

    # Act
    pdf = render_pdf(estrutura, {}, {})

    # Assert
    assert _cor(pdf, 20 * MM + 150, 20 * MM + 3) == (238, 242, 247)
    assert _cor(pdf, 20 * MM + 150, 200) == (255, 255, 255)


def test_deveria_afastar_o_texto_pelo_preenchimento_interno_do_bloco() -> None:
    # Arrange
    sem = montar_estrutura([{"type": "text", "id": "a", "text": "Texto"}], fields=[])
    com = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Texto", "background": "#EEF2F7", "padding_mm": 10}],
        fields=[],
    )

    # Act
    esquerda_sem = ler_pdf(render_pdf(sem, {}, {}))[0].primeiro[0]  # type: ignore[index]
    esquerda_com = ler_pdf(render_pdf(com, {}, {}))[0].primeiro[0]  # type: ignore[index]

    # Assert
    assert esquerda_com - esquerda_sem == pytest.approx(10 * MM, abs=3)


def test_deveria_desenhar_a_borda_nos_quatro_lados_por_padrao_e_so_nos_lados_pedidos() -> None:
    # Arrange
    borda = {"color": "#FF0000", "width_pt": 2}
    todos = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Texto", "border": borda, "padding_mm": 5}],
        fields=[],
    )
    embaixo = montar_estrutura(
        [
            {
                "type": "text",
                "id": "a",
                "text": "Texto",
                "border": {**borda, "sides": ["bottom"]},
                "padding_mm": 5,
            }
        ],
        fields=[],
    )

    # Act
    colunas = (round(20 * MM) - 3, round(20 * MM) + 3)  # a faixa da margem esquerda
    com_quatro_lados = _quantos_vermelhos(render_pdf(todos, {}, {}), colunas)
    com_um_lado = _quantos_vermelhos(render_pdf(embaixo, {}, {}), colunas)

    # Assert
    assert com_quatro_lados >= 30
    assert com_um_lado <= 14


def test_deveria_manter_o_texto_extraivel_no_bloco_com_fundo_e_borda() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [
            {
                "type": "text",
                "id": "a",
                "text": "{{avaliacao}}",
                "background": "#EEF2F7",
                "border": {"color": "#333333", "width_pt": 1},
                "padding_mm": 4,
            }
        ]
    )

    # Act
    texto = ler_pdf(render_pdf(estrutura, {"avaliacao": "Texto no quadro"}, {}))[0].texto

    # Assert
    assert "Texto no quadro" in texto


def test_deveria_desenhar_a_divisoria_com_a_cor_e_a_espessura_do_modelo() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "divider", "id": "d", "color": "#FF0000", "thickness_pt": 3}], fields=[]
    )

    # Act
    pdf = render_pdf(estrutura, {}, {})

    # Assert
    assert _quantos_vermelhos(pdf) > 100


# endregion


# region Tabela e linha de células
def _tabela(**extra: Any) -> dict[str, Any]:
    return {
        "type": "table",
        "id": "tabela",
        "columns": ["Domínio", "Resultado", "Nota"],
        "rows": [["Atenção", "{{avaliacao}}", "8"], ["Memória", "Adequada", "9"]],
        **extra,
    }


def test_deveria_escrever_o_texto_do_cabecalho_e_de_todas_as_celulas_da_tabela() -> None:
    # Arrange
    estrutura = montar_estrutura([_tabela()])

    # Act
    texto = ler_pdf(render_pdf(estrutura, {"avaliacao": "Preservada"}, {}))[0].texto

    # Assert
    for esperado in ("Domínio", "Resultado", "Nota", "Atenção", "Preservada", "Memória", "9"):
        assert esperado in texto
    assert "{{" not in texto


def test_deveria_pintar_o_fundo_do_cabecalho_e_as_listras_da_tabela() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [_tabela(header_fill="#FF0000", stripe_fill="#00FF00", rows=[["a", "b", "c"]] * 4)],
        fields=[],
    )

    # Act
    imagem = renderizar(render_pdf(estrutura, {}, {}))

    # Assert
    cores = {imagem.getpixel((x, y)) for x in range(60, 540, 7) for y in range(56, 160, 3)}
    assert (255, 0, 0) in cores
    assert (0, 255, 0) in cores


def test_deveria_desenhar_a_grade_da_tabela() -> None:
    # Arrange
    sem = montar_estrutura([_tabela()])
    com = montar_estrutura([_tabela(grid={"color": "#FF0000", "width_pt": 1.5})])

    # Act
    sem_grade = _quantos_vermelhos(render_pdf(sem, {}, {}))
    com_grade = _quantos_vermelhos(render_pdf(com, {}, {}))

    # Assert
    assert sem_grade == 0
    assert com_grade > 200


def test_deveria_dividir_a_largura_das_colunas_pelos_pesos() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [
            {
                "type": "table",
                "id": "t",
                "columns": ["A", "B"],
                "rows": [["x", "y"]],
                "column_weights": [1, 3],
            }
        ],
        fields=[],
    )

    # Act
    texto_pagina = ler_pdf(render_pdf(estrutura, {}, {}))[0]
    imagem_largura = texto_pagina.largura

    # Assert: a segunda coluna começa a 1/4 da largura útil (a primeira tem peso 1 de 4)
    util = imagem_largura - 40 * MM
    segunda = _esquerda_de(render_pdf(estrutura, {}, {}), "B")
    assert segunda == pytest.approx(20 * MM + util / 4, abs=12)


def test_deveria_alinhar_a_coluna_a_direita_quando_o_modelo_pede() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [
            {
                "type": "table",
                "id": "t",
                "columns": ["A", "B"],
                "rows": [["x", "y"]],
                "column_align": ["left", "right"],
            }
        ],
        fields=[],
    )

    # Act
    pagina = ler_pdf(render_pdf(estrutura, {}, {}))[0]

    # Assert: o último caractere visível encosta perto da margem direita (menos o preenchimento)
    assert pagina.ultimo is not None
    assert pagina.largura - 20 * MM - pagina.ultimo[2] < 12


def test_deveria_repetir_o_cabecalho_da_tabela_ao_quebrar_de_pagina() -> None:
    # Arrange
    linhas = [[f"linha{i}", "valor"] for i in range(100)]
    estrutura = montar_estrutura(
        [{"type": "table", "id": "t", "columns": ["Coluna A", "Coluna B"], "rows": linhas}],
        fields=[],
    )

    # Act
    paginas = ler_pdf(render_pdf(estrutura, {}, {}))

    # Assert
    assert len(paginas) >= 2
    assert all("Coluna A" in pagina.texto for pagina in paginas)


def test_deveria_colocar_as_celulas_da_linha_lado_a_lado() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [
            {
                "type": "row",
                "id": "linha",
                "cells": [
                    {"weight": 1, "blocks": [{"type": "text", "id": "e", "text": "Esquerda"}]},
                    {"weight": 1, "blocks": [{"type": "text", "id": "d", "text": "Direita"}]},
                ],
            }
        ],
        fields=[],
    )

    # Act
    pdf = render_pdf(estrutura, {}, {})

    # Assert
    esquerda, direita = _esquerda_de(pdf, "Esquerda"), _esquerda_de(pdf, "Direita")
    assert direita - esquerda > 100
    assert _topo_de(pdf, "Esquerda") == pytest.approx(_topo_de(pdf, "Direita"), abs=2)


def _celula(i: int) -> dict[str, Any]:
    return {
        "weight": 1,
        "blocks": [
            {"type": "heading", "id": f"h{i}", "text": f"Titulo{i}"},
            {"type": "text", "id": f"t{i}", "text": f"Corpo{i}"},
        ],
    }


def test_deveria_aceitar_linha_com_tres_celulas_e_varios_blocos_por_celula() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "row", "id": "linha", "cells": [_celula(1), _celula(2), _celula(3)]}], fields=[]
    )

    # Act
    texto = ler_pdf(render_pdf(estrutura, {}, {}))[0].texto

    # Assert
    for i in (1, 2, 3):
        assert f"Titulo{i}" in texto and f"Corpo{i}" in texto


def _esquerda_de(pdf: bytes, palavra: str) -> float:
    """Posição x (pt) do primeiro caractere da palavra, buscada no texto da página."""
    import pypdfium2 as pdfium

    texto_pagina = pdfium.PdfDocument(pdf)[0].get_textpage()
    indice = texto_pagina.get_text_range().index(palavra)
    return float(texto_pagina.get_charbox(indice)[0])


def _topo_de(pdf: bytes, palavra: str) -> float:
    import pypdfium2 as pdfium

    texto_pagina = pdfium.PdfDocument(pdf)[0].get_textpage()
    indice = texto_pagina.get_text_range().index(palavra)
    return float(texto_pagina.get_charbox(indice)[3])


# endregion


# region Imagens
ASSET = uuid.UUID("11111111-1111-4111-8111-111111111111")
AZUL = (30, 90, 160)


def _bloco_imagem(**extra: Any) -> dict[str, Any]:
    return {
        "type": "image",
        "id": "logo",
        "role": "logo",
        "width_mm": 40,
        "height_mm": 20,
        "asset_id": str(ASSET),
        **extra,
    }


def _pixels_azuis(pdf: bytes) -> list[tuple[int, int]]:
    imagem = renderizar(pdf)
    return [
        (x, y)
        for x in range(imagem.width)
        for y in range(imagem.height)
        if imagem.getpixel((x, y)) == AZUL
    ]


def test_deveria_desenhar_a_imagem_ligada_no_tamanho_do_bloco() -> None:
    # Arrange
    estrutura = montar_estrutura([_bloco_imagem()], fields=[])
    imagens = {ASSET: gerar_png(80, 40, AZUL)}

    # Act
    pixels = _pixels_azuis(render_pdf(estrutura, {}, imagens))

    # Assert
    xs = [x for x, _ in pixels]
    ys = [y for _, y in pixels]
    assert max(xs) - min(xs) == pytest.approx(40 * MM, abs=3)
    assert max(ys) - min(ys) == pytest.approx(20 * MM, abs=3)
    assert min(xs) == pytest.approx(20 * MM, abs=3)


def test_deveria_alinhar_a_imagem_pelo_alinhamento_do_bloco() -> None:
    # Arrange
    estrutura = montar_estrutura([_bloco_imagem(align="right")], fields=[])
    imagens = {ASSET: gerar_png(80, 40, AZUL)}

    # Act
    pixels = _pixels_azuis(render_pdf(estrutura, {}, imagens))

    # Assert
    assert max(x for x, _ in pixels) == pytest.approx(595 - 20 * MM, abs=3)


@pytest.mark.parametrize("com_arquivo", ["sem_asset_id", "copia_ausente", "bytes_invalidos"])
def test_deveria_reservar_o_espaco_da_imagem_ausente_sem_falhar(com_arquivo: str) -> None:
    # Arrange
    bloco = _bloco_imagem()
    if com_arquivo == "sem_asset_id":
        bloco.pop("asset_id")
    imagens = {ASSET: b"isto nao e uma imagem"} if com_arquivo == "bytes_invalidos" else {}
    seguinte = {"type": "text", "id": "depois", "text": "Depois"}
    com_imagem = montar_estrutura([_bloco_imagem(), seguinte], fields=[])
    ausente = montar_estrutura([bloco, seguinte], fields=[])

    # Act
    topo_com = _topo_de(render_pdf(com_imagem, {}, {ASSET: gerar_png(80, 40, AZUL)}), "Depois")
    pdf = render_pdf(ausente, {}, imagens)

    # Assert
    assert _pixels_azuis(pdf) == []
    assert _topo_de(pdf, "Depois") == pytest.approx(topo_com, abs=2)


def test_deveria_desenhar_a_imagem_dentro_da_celula_da_linha() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [
            {
                "type": "row",
                "id": "linha",
                "cells": [
                    {"weight": 1, "blocks": [_bloco_imagem()]},
                    {"weight": 2, "blocks": [{"type": "text", "id": "t", "text": "Clínica"}]},
                ],
            }
        ],
        fields=[],
    )

    # Act
    pdf = render_pdf(estrutura, {}, {ASSET: gerar_png(80, 40, AZUL)})

    # Assert
    assert len(_pixels_azuis(pdf)) > 1000
    assert "Clínica" in ler_pdf(pdf)[0].texto


# endregion


# region Cabeçalho, rodapé e número de página
def _tabela_longa() -> dict[str, Any]:
    linhas = [[f"linha{i}", "valor"] for i in range(100)]
    return {"type": "table", "id": "t", "columns": ["Coluna A", "Coluna B"], "rows": linhas}


def _pagina_com(cabecalho: str, rodape: str, **extra: Any) -> dict[str, Any]:
    return {
        "header": [{"type": "text", "id": "cab", "text": cabecalho}],
        "footer": [{"type": "text", "id": "rod", "text": rodape}],
        **extra,
    }


def test_deveria_repetir_o_cabecalho_e_o_rodape_em_todas_as_paginas() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [_tabela_longa()], fields=[], page=_pagina_com("Clínica Exemplo", "Documento sigiloso")
    )

    # Act
    paginas = ler_pdf(render_pdf(estrutura, {}, {}))

    # Assert
    assert len(paginas) >= 2
    for pagina in paginas:
        assert "Clínica Exemplo" in pagina.texto
        assert "Documento sigiloso" in pagina.texto


def test_deveria_mostrar_o_cabecalho_so_na_primeira_pagina_e_o_rodape_em_todas() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [_tabela_longa()],
        fields=[],
        page=_pagina_com("Clínica Exemplo", "Documento sigiloso", header_pages="first"),
    )

    # Act
    paginas = ler_pdf(render_pdf(estrutura, {}, {}))

    # Assert
    assert "Clínica Exemplo" in paginas[0].texto
    assert all("Clínica Exemplo" not in pagina.texto for pagina in paginas[1:])
    assert all("Documento sigiloso" in pagina.texto for pagina in paginas)


def test_deveria_numerar_as_paginas_com_o_total_conhecido() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [_tabela_longa()],
        fields=[],
        page=_pagina_com("Cabeçalho", "Página {{pagina}} de {{total_paginas}}"),
    )

    # Act
    paginas = ler_pdf(render_pdf(estrutura, {}, {}))

    # Assert
    total = len(paginas)
    assert total >= 2
    for numero, pagina in enumerate(paginas, start=1):
        assert f"Página {numero} de {total}" in pagina.texto
        assert "{{" not in pagina.texto


def test_deveria_empurrar_o_corpo_para_baixo_da_altura_do_cabecalho() -> None:
    # Arrange
    sem = montar_estrutura([{"type": "text", "id": "a", "text": "Corpo"}], fields=[])
    com = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Corpo"}],
        fields=[],
        page=_pagina_com("Cabeçalho\nem duas linhas", "Rodapé"),
    )

    # Act
    topo_sem = _topo_de(render_pdf(sem, {}, {}), "Corpo")
    pdf_com = render_pdf(com, {}, {})

    # Assert
    assert _topo_de(pdf_com, "Corpo") < topo_sem - 20
    assert _topo_de(pdf_com, "Corpo") < _topo_de(pdf_com, "Cabeçalho")


def test_deveria_desenhar_o_rodape_junto_da_margem_inferior() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Corpo"}],
        fields=[],
        page=_pagina_com("Cabeçalho", "Rodapé fixo"),
    )

    # Act
    pdf = render_pdf(estrutura, {}, {})

    # Assert
    assert _topo_de(pdf, "Rodapé fixo") < 20 * MM + 30


def test_deveria_aceitar_cabecalho_com_linha_de_celulas_e_imagem() -> None:
    # Arrange
    cabecalho = {
        "type": "row",
        "id": "cab",
        "cells": [
            {"weight": 1, "blocks": [_bloco_imagem(id="logo")]},
            {"weight": 3, "blocks": [{"type": "text", "id": "nome", "text": "Clínica Exemplo"}]},
        ],
    }
    estrutura = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Corpo"}],
        fields=[],
        page={"header": [cabecalho]},
    )

    # Act
    pdf = render_pdf(estrutura, {}, {ASSET: gerar_png(80, 40, AZUL)})

    # Assert
    assert "Clínica Exemplo" in ler_pdf(pdf)[0].texto
    assert len(_pixels_azuis(pdf)) > 1000


# endregion


# region Fontes embutidas
def test_deveria_embutir_no_pdf_o_subconjunto_da_fonte_usada() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [
            {"type": "text", "id": "a", "text": "Texto em Carlito"},
            {"type": "text", "id": "b", "text": "Texto em Liberation", "font": "arial"},
        ],
        fields=[],
        styles={"fonts": {"arial": {"family": "Arial", "size_pt": 12, "bold": True}}},
    )

    # Act
    pdf = render_pdf(estrutura, {}, {})

    # Assert
    assert re.search(rb"/BaseFont /[A-Z]{6}\+Carlito-Regular", pdf)
    assert re.search(rb"/BaseFont /[A-Z]{6}\+LiberationSans-Bold", pdf)
    assert pdf.count(b"/FontFile2") >= 2


def test_deveria_gerar_o_pdf_de_nome_de_fonte_desconhecido_com_a_fonte_padrao() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Texto", "font": "x"}],
        fields=[],
        styles={"fonts": {"x": {"family": "FonteInexistente", "size_pt": 12}}},
    )

    # Act
    pdf = render_pdf(estrutura, {}, {})

    # Assert
    assert re.search(rb"/BaseFont /[A-Z]{6}\+Carlito-Regular", pdf)
    assert "Texto" in ler_pdf(pdf)[0].texto


def test_deveria_nao_gravar_nome_de_paciente_nem_do_modelo_nos_metadados_do_pdf() -> None:
    # Arrange
    estrutura = montar_estrutura()

    # Act
    pdf = render_pdf(estrutura, {"avaliacao": "Paciente Fictício"}, {})

    # Assert
    assert b"/Title (Laudo)" in pdf
    assert b"Paciente" not in pdf.split(b"/Title")[1][:400]


# endregion


def test_deveria_registrar_so_o_id_da_imagem_ilegivel_sem_os_bytes(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    estrutura = montar_estrutura([_bloco_imagem()], fields=[])

    # Act
    with caplog.at_level(logging.DEBUG):
        render_pdf(estrutura, {}, {ASSET: b"isto nao e uma imagem"})

    # Assert
    assert [r.getMessage() for r in caplog.records if r.name == "saudia.reports"] == [
        f"event=report_image_unreadable asset={ASSET} code=image_unreadable"
    ]
    assert "isto nao e uma imagem" not in caplog.text
