"""Renderizador de Word do laudo: página, texto editável, estilo, tabelas, imagens e cabeçalho."""

import io
import logging
import uuid
from typing import Any

import pytest
from docx import Document
from docx.document import Document as DocxDocument
from docx.shared import Mm, Pt
from docx.text.paragraph import Paragraph

from app.modules.reports.services.docx_renderer import render_docx
from tests.support.estruturas import montar_estrutura
from tests.support.images import gerar_png

ASSET = uuid.UUID("11111111-1111-4111-8111-111111111111")
AZUL = (30, 90, 160)


def _abrir(dados: bytes) -> DocxDocument:
    return Document(io.BytesIO(dados))


def _textos(documento: DocxDocument) -> list[str]:
    return [paragrafo.text for paragrafo in documento.paragraphs]


def _xml(paragrafo: Paragraph) -> str:
    return str(paragrafo._p.xml)  # noqa: SLF001


# region Página e metadados
def test_deveria_gerar_um_docx_que_o_python_docx_reabre_com_a_pagina_a4_em_retrato() -> None:
    # Arrange
    estrutura = montar_estrutura()

    # Act
    documento = _abrir(render_docx(estrutura, {"avaliacao": "Texto fictício"}, {}))

    # Assert
    secao = documento.sections[0]
    assert secao.page_width == pytest.approx(Mm(210), abs=Mm(0.5))
    assert secao.page_height == pytest.approx(Mm(297), abs=Mm(0.5))


def test_deveria_gerar_a_pagina_letter_em_paisagem_com_as_margens_do_modelo() -> None:
    # Arrange
    estrutura = montar_estrutura(
        page={
            "size": "Letter",
            "orientation": "landscape",
            "margins_mm": {"left": 35, "right": 15, "top": 25, "bottom": 18},
        }
    )

    # Act
    secao = _abrir(render_docx(estrutura, {}, {})).sections[0]

    # Assert
    assert secao.page_width == pytest.approx(Mm(279.4), abs=Mm(0.5))
    assert secao.page_height == pytest.approx(Mm(215.9), abs=Mm(0.5))
    assert secao.left_margin == pytest.approx(Mm(35), abs=Mm(0.2))
    assert secao.right_margin == pytest.approx(Mm(15), abs=Mm(0.2))
    assert secao.top_margin == pytest.approx(Mm(25), abs=Mm(0.2))
    assert secao.bottom_margin == pytest.approx(Mm(18), abs=Mm(0.2))


def test_deveria_nao_gravar_autor_nem_nome_de_programa_nos_metadados_do_docx() -> None:
    # Arrange
    estrutura = montar_estrutura()

    # Act
    propriedades = _abrir(render_docx(estrutura, {}, {})).core_properties

    # Assert
    assert propriedades.author == ""
    assert propriedades.last_modified_by == ""
    assert propriedades.title == "Laudo"


# endregion


# region Texto, fonte e espaçamento
def test_deveria_escrever_o_texto_dos_blocos_como_paragrafos_editaveis_na_ordem() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [
            {"type": "heading", "id": "titulo", "text": "Laudo Terapêutico"},
            {"type": "text", "id": "parecer", "text": "{{avaliacao}}"},
            {"type": "text", "id": "fim", "text": "Fim do documento"},
        ]
    )

    # Act
    textos = _textos(_abrir(render_docx(estrutura, {"avaliacao": "Corpo do parecer"}, {})))

    # Assert
    visiveis = [texto for texto in textos if texto]
    assert visiveis == ["Laudo Terapêutico", "Corpo do parecer", "Fim do documento"]


def test_deveria_deixar_em_branco_o_campo_sem_valor_sem_mostrar_marcador_nem_none() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "text", "id": "parecer", "text": "Avaliação: {{avaliacao}}."}]
    )

    # Act
    textos = _textos(_abrir(render_docx(estrutura, {"avaliacao": None}, {})))

    # Assert
    assert "Avaliação: ." in textos
    assert all("{{" not in texto and "None" not in texto for texto in textos)


def test_deveria_usar_quebra_de_linha_do_word_onde_o_valor_tem_quebra() -> None:
    # Arrange
    estrutura = montar_estrutura()

    # Act
    documento = _abrir(render_docx(estrutura, {"avaliacao": "linha um\nlinha dois"}, {}))

    # Assert
    paragrafo = next(p for p in documento.paragraphs if "linha um" in p.text)
    assert paragrafo.text == "linha um\nlinha dois"


def test_deveria_manter_como_texto_a_marcacao_que_vem_no_valor() -> None:
    # Arrange
    estrutura = montar_estrutura()
    valor = '<b>negrito</b> <img src="file:///x.png"/> A & B'

    # Act
    textos = _textos(_abrir(render_docx(estrutura, {"avaliacao": valor}, {})))

    # Assert
    assert valor in textos


def test_deveria_gravar_o_nome_da_fonte_do_modelo_como_esta_e_aplicar_o_estilo() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Texto", "font": "f"}],
        fields=[],
        styles={
            "fonts": {
                "f": {
                    "family": "Calibri",
                    "size_pt": 13,
                    "bold": True,
                    "italic": True,
                    "color": "#222222",
                }
            }
        },
    )

    # Act
    corrida = _abrir(render_docx(estrutura, {}, {})).paragraphs[0].runs[0]

    # Assert
    assert corrida.font.name == "Calibri"
    assert corrida.font.size == Pt(13)
    assert corrida.font.bold is True
    assert corrida.font.italic is True
    assert str(corrida.font.color.rgb) == "222222"


def test_deveria_manter_o_nome_de_fonte_desconhecido_para_o_word_substituir() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Texto", "font": "f"}],
        fields=[],
        styles={"fonts": {"f": {"family": "FonteInexistente", "size_pt": 12}}},
    )

    # Act
    corrida = _abrir(render_docx(estrutura, {}, {})).paragraphs[0].runs[0]

    # Assert
    assert corrida.font.name == "FonteInexistente"


def test_deveria_usar_calibri_11_e_titulo_em_negrito_quando_o_bloco_nao_tem_fonte() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [
            {"type": "heading", "id": "t", "text": "Título", "level": 1},
            {"type": "text", "id": "a", "text": "Corpo"},
        ],
        fields=[],
    )

    # Act
    paragrafos = _abrir(render_docx(estrutura, {}, {})).paragraphs

    # Assert
    titulo, corpo = paragrafos[0].runs[0], paragrafos[1].runs[0]
    assert (titulo.font.name, titulo.font.size, titulo.font.bold) == ("Calibri", Pt(16), True)
    assert (corpo.font.name, corpo.font.size, corpo.font.bold) == ("Calibri", Pt(11), None)


@pytest.mark.parametrize(
    ("alinhamento", "esperado"), [("left", 0), ("center", 1), ("right", 2), ("justify", 3)]
)
def test_deveria_alinhar_o_paragrafo_como_o_modelo(alinhamento: str, esperado: int) -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Texto", "align": alinhamento}], fields=[]
    )

    # Act
    paragrafo = _abrir(render_docx(estrutura, {}, {})).paragraphs[0]

    # Assert
    assert int(paragrafo.alignment or 0) == esperado


def test_deveria_aplicar_o_espaco_antes_e_depois_do_bloco() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Texto", "space_before_mm": 5, "space_after_mm": 8}],
        fields=[],
    )

    # Act
    formato = _abrir(render_docx(estrutura, {}, {})).paragraphs[0].paragraph_format

    # Assert
    assert formato.space_before == pytest.approx(Mm(5), abs=Mm(0.1))
    assert formato.space_after == pytest.approx(Mm(8), abs=Mm(0.1))


# endregion


# region Fundo, borda, preenchimento e divisória
def test_deveria_aplicar_fundo_e_borda_por_lado_no_paragrafo() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [
            {
                "type": "text",
                "id": "a",
                "text": "Texto",
                "background": "#EEF2F7",
                "border": {"color": "#FF0000", "width_pt": 1.5, "sides": ["bottom", "left"]},
                "padding_mm": 3,
            }
        ],
        fields=[],
    )

    # Act
    xml = _xml(_abrir(render_docx(estrutura, {}, {})).paragraphs[0])

    # Assert
    assert 'w:fill="EEF2F7"' in xml
    assert "<w:bottom " in xml and "<w:left " in xml
    assert "<w:top " not in xml and "<w:right " not in xml
    assert 'w:color="FF0000"' in xml
    assert 'w:sz="12"' in xml  # 1,5 pt em oitavos de ponto


def test_deveria_desenhar_a_divisoria_como_paragrafo_com_borda_inferior() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "divider", "id": "d", "color": "#FF0000", "thickness_pt": 3}], fields=[]
    )

    # Act
    xml = _xml(_abrir(render_docx(estrutura, {}, {})).paragraphs[0])

    # Assert
    assert "<w:bottom " in xml
    assert 'w:color="FF0000"' in xml
    assert 'w:sz="24"' in xml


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


def test_deveria_escrever_a_tabela_do_word_com_o_texto_de_cada_celula() -> None:
    # Arrange
    estrutura = montar_estrutura([_tabela()])

    # Act
    documento = _abrir(render_docx(estrutura, {"avaliacao": "Preservada"}, {}))

    # Assert
    tabela = documento.tables[0]
    assert (len(tabela.rows), len(tabela.columns)) == (3, 3)
    assert [c.text for c in tabela.rows[0].cells] == ["Domínio", "Resultado", "Nota"]
    assert [c.text for c in tabela.rows[1].cells] == ["Atenção", "Preservada", "8"]
    assert [c.text for c in tabela.rows[2].cells] == ["Memória", "Adequada", "9"]


def test_deveria_destacar_o_cabecalho_da_tabela_e_repeti_lo_nas_paginas() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [_tabela(header_fill="#FF0000", header_font="cab")],
        styles={"fonts": {"cab": {"family": "Arial", "size_pt": 12, "bold": True}}},
    )

    # Act
    tabela = _abrir(render_docx(estrutura, {}, {})).tables[0]

    # Assert
    primeira = tabela.rows[0]
    assert 'w:fill="FF0000"' in str(primeira.cells[0]._tc.xml)  # noqa: SLF001
    assert "<w:tblHeader" in str(primeira._tr.xml)  # noqa: SLF001
    corrida = primeira.cells[0].paragraphs[0].runs[0]
    assert (corrida.font.name, corrida.font.bold) == ("Arial", True)


def test_deveria_pintar_as_listras_e_desenhar_a_grade() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [
            _tabela(
                stripe_fill="#00FF00",
                grid={"color": "#112233", "width_pt": 1},
                rows=[["a", "b", "c"]] * 4,
            )
        ],
        fields=[],
    )

    # Act
    tabela = _abrir(render_docx(estrutura, {}, {})).tables[0]

    # Assert
    preenchimentos = ['w:fill="00FF00"' in str(r.cells[0]._tc.xml) for r in tabela.rows[1:]]  # noqa: SLF001
    assert preenchimentos == [False, True, False, True]
    bordas = str(tabela._tbl.xml)  # noqa: SLF001
    assert "<w:insideH " in bordas and "<w:insideV " in bordas
    assert 'w:color="112233"' in bordas


def test_deveria_dividir_a_largura_das_colunas_pelos_pesos_e_alinhar_por_coluna() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [
            {
                "type": "table",
                "id": "t",
                "columns": ["A", "B"],
                "rows": [["x", "y"]],
                "column_weights": [1, 3],
                "column_align": ["left", "right"],
            }
        ],
        fields=[],
    )

    # Act
    tabela = _abrir(render_docx(estrutura, {}, {})).tables[0]

    # Assert
    larguras = [coluna.width for coluna in tabela.columns]
    assert larguras[1] == pytest.approx(larguras[0] * 3, rel=0.02)
    assert int(tabela.rows[1].cells[1].paragraphs[0].alignment or 0) == 2


def test_deveria_escrever_a_linha_de_celulas_como_tabela_sem_grade() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [
            {
                "type": "row",
                "id": "linha",
                "cells": [
                    {"weight": 1, "blocks": [{"type": "text", "id": "e", "text": "Esquerda"}]},
                    {
                        "weight": 2,
                        "valign": "middle",
                        "blocks": [
                            {"type": "heading", "id": "t", "text": "Clínica"},
                            {"type": "text", "id": "d", "text": "Direita"},
                        ],
                    },
                ],
            }
        ],
        fields=[],
    )

    # Act
    tabela = _abrir(render_docx(estrutura, {}, {})).tables[0]

    # Assert
    assert (len(tabela.rows), len(tabela.columns)) == (1, 2)
    esquerda, direita = tabela.rows[0].cells
    assert esquerda.text == "Esquerda"
    assert [p.text for p in direita.paragraphs] == ["Clínica", "Direita"]
    assert direita.width == pytest.approx(esquerda.width * 2, rel=0.02)
    assert "<w:insideH" not in str(tabela._tbl.xml)  # noqa: SLF001


# endregion


# region Imagens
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


def test_deveria_inserir_a_imagem_no_tamanho_do_bloco() -> None:
    # Arrange
    estrutura = montar_estrutura([_bloco_imagem(align="center")], fields=[])

    # Act
    documento = _abrir(render_docx(estrutura, {}, {ASSET: gerar_png(80, 40, AZUL)}))

    # Assert
    imagem = documento.inline_shapes[0]
    assert imagem.width == pytest.approx(Mm(40), abs=Mm(0.2))
    assert imagem.height == pytest.approx(Mm(20), abs=Mm(0.2))
    assert int(documento.paragraphs[0].alignment or 0) == 1


@pytest.mark.parametrize("variante", ["sem_asset_id", "copia_ausente", "bytes_invalidos"])
def test_deveria_reservar_o_espaco_da_imagem_ausente_sem_falhar(variante: str) -> None:
    # Arrange
    bloco = _bloco_imagem()
    if variante == "sem_asset_id":
        bloco.pop("asset_id")
    imagens = {ASSET: b"isto nao e uma imagem"} if variante == "bytes_invalidos" else {}
    estrutura = montar_estrutura([bloco], fields=[])

    # Act
    documento = _abrir(render_docx(estrutura, {}, imagens))

    # Assert
    assert len(documento.inline_shapes) == 0
    formato = documento.paragraphs[0].paragraph_format
    assert formato.line_spacing == pytest.approx(Mm(20), abs=Mm(0.2))


def test_deveria_inserir_a_imagem_dentro_da_celula_da_linha() -> None:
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
    documento = _abrir(render_docx(estrutura, {}, {ASSET: gerar_png(80, 40, AZUL)}))

    # Assert
    assert len(documento.inline_shapes) == 1
    assert documento.tables[0].rows[0].cells[1].text == "Clínica"


# endregion


# region Cabeçalho, rodapé e número de página
def _pagina_com(cabecalho: str, rodape: str, **extra: Any) -> dict[str, Any]:
    return {
        "header": [{"type": "text", "id": "cab", "text": cabecalho}],
        "footer": [{"type": "text", "id": "rod", "text": rodape}],
        **extra,
    }


def test_deveria_colocar_cabecalho_e_rodape_nas_secoes_do_documento_e_nao_no_corpo() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Corpo"}],
        fields=[],
        page=_pagina_com("Clínica Exemplo", "Documento sigiloso"),
    )

    # Act
    documento = _abrir(render_docx(estrutura, {}, {}))

    # Assert
    secao = documento.sections[0]
    assert [p.text for p in secao.header.paragraphs if p.text] == ["Clínica Exemplo"]
    assert [p.text for p in secao.footer.paragraphs if p.text] == ["Documento sigiloso"]
    assert _textos(documento) == ["Corpo"]
    assert secao.different_first_page_header_footer is False


def test_deveria_usar_cabecalho_distinto_na_primeira_pagina_quando_o_modelo_pede() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Corpo"}],
        fields=[],
        page=_pagina_com("Clínica Exemplo", "Documento sigiloso", header_pages="first"),
    )

    # Act
    secao = _abrir(render_docx(estrutura, {}, {})).sections[0]

    # Assert
    assert secao.different_first_page_header_footer is True
    assert [p.text for p in secao.first_page_header.paragraphs if p.text] == ["Clínica Exemplo"]
    assert [p.text for p in secao.header.paragraphs if p.text] == []
    assert [p.text for p in secao.first_page_footer.paragraphs if p.text] == ["Documento sigiloso"]
    assert [p.text for p in secao.footer.paragraphs if p.text] == ["Documento sigiloso"]


def test_deveria_usar_campos_do_word_para_o_numero_da_pagina_e_o_total() -> None:
    # Arrange
    estrutura = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Corpo"}],
        fields=[],
        page=_pagina_com("Cabeçalho", "Página {{pagina}} de {{total_paginas}}"),
    )

    # Act
    rodape = _abrir(render_docx(estrutura, {}, {})).sections[0].footer
    xml = str(rodape._element.xml)  # noqa: SLF001

    # Assert
    assert 'w:instr="PAGE"' in xml
    assert 'w:instr="NUMPAGES"' in xml
    assert "{{" not in xml
    assert "Página " in xml and " de " in xml


def test_deveria_aceitar_cabecalho_com_linha_de_celulas_e_imagem() -> None:
    # Arrange
    cabecalho = {
        "type": "row",
        "id": "cab",
        "cells": [
            {"weight": 1, "blocks": [_bloco_imagem()]},
            {"weight": 3, "blocks": [{"type": "text", "id": "nome", "text": "Clínica Exemplo"}]},
        ],
    }
    estrutura = montar_estrutura(
        [{"type": "text", "id": "a", "text": "Corpo"}], fields=[], page={"header": [cabecalho]}
    )

    # Act
    cabecalho_word = (
        _abrir(render_docx(estrutura, {}, {ASSET: gerar_png(80, 40, AZUL)})).sections[0].header
    )

    # Assert
    assert cabecalho_word.tables[0].rows[0].cells[1].text == "Clínica Exemplo"
    assert "<pic:pic" in str(cabecalho_word._element.xml)  # noqa: SLF001


# endregion


def test_deveria_registrar_so_o_id_da_imagem_ilegivel_sem_os_bytes(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    estrutura = montar_estrutura([_bloco_imagem()], fields=[])

    # Act
    with caplog.at_level(logging.DEBUG):
        render_docx(estrutura, {}, {ASSET: b"isto nao e uma imagem"})

    # Assert
    assert [r.getMessage() for r in caplog.records if r.name == "saudia.reports"] == [
        f"event=report_image_unreadable asset={ASSET} code=image_unreadable"
    ]
    assert "isto nao e uma imagem" not in caplog.text
