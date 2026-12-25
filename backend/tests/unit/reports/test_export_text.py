"""Substituição dos marcadores {{campo}} no texto do laudo exportado e escape de marcação."""

from typing import Any

from app.modules.reports.services.export_text import (
    escape_markup,
    field_texts,
    fill_page_markers,
    fill_text,
    split_lines,
    split_page_markers,
)
from app.modules.templates.schemas.structure import TemplateStructure


def _estrutura() -> TemplateStructure:
    dados: dict[str, Any] = {
        "schema_version": 2,
        "blocks": [{"type": "text", "id": "parecer", "text": "{{avaliacao}}"}],
        "fields": [
            {"id": "clinica", "label": "Clínica", "kind": "fixed", "value": "Clínica Exemplo"},
            {
                "id": "avaliacao",
                "label": "Avaliação",
                "kind": "variable",
                "data_type": "long_text",
                "instruction": "Resumir a avaliação",
            },
            {
                "id": "observacao",
                "label": "Observação",
                "kind": "variable",
                "instruction": "Observações extras",
            },
        ],
    }
    return TemplateStructure.model_validate(dados)


# region Valores dos campos
def test_deveria_usar_o_valor_do_modelo_para_campo_fixo() -> None:
    # Arrange
    estrutura = _estrutura()

    # Act
    textos = field_texts(estrutura, {})

    # Assert
    assert textos["clinica"] == "Clínica Exemplo"


def test_deveria_usar_o_valor_do_laudo_para_campo_variavel() -> None:
    # Arrange
    estrutura = _estrutura()

    # Act
    textos = field_texts(estrutura, {"avaliacao": "Paciente Fictício colaborou."})

    # Assert
    assert textos["avaliacao"] == "Paciente Fictício colaborou."


def test_deveria_deixar_em_branco_o_campo_variavel_sem_valor_e_nunca_escrever_none() -> None:
    # Arrange
    estrutura = _estrutura()

    # Act
    textos = field_texts(estrutura, {"avaliacao": None})

    # Assert
    assert textos["avaliacao"] == ""
    assert textos["observacao"] == ""
    assert "None" not in "".join(textos.values())


def test_deveria_ignorar_valor_do_laudo_para_campo_fixo() -> None:
    # Arrange
    estrutura = _estrutura()

    # Act
    textos = field_texts(estrutura, {"clinica": "Outro nome"})

    # Assert
    assert textos["clinica"] == "Clínica Exemplo"


# endregion


# region Substituição no texto
def test_deveria_trocar_cada_marcador_pelo_valor_do_campo() -> None:
    # Arrange
    textos = {"clinica": "Clínica Exemplo", "avaliacao": "Texto fictício"}

    # Act
    resultado = fill_text("{{clinica}}: {{avaliacao}}", textos)

    # Assert
    assert resultado == "Clínica Exemplo: Texto fictício"


def test_deveria_deixar_em_branco_o_marcador_sem_valor_sem_mostrar_o_marcador() -> None:
    # Arrange
    textos = {"avaliacao": ""}

    # Act
    resultado = fill_text("Avaliação: {{avaliacao}}.", textos)

    # Assert
    assert resultado == "Avaliação: ."
    assert "{{" not in resultado


def test_deveria_nao_expandir_marcador_que_veio_dentro_de_um_valor() -> None:
    # Arrange
    textos = {"avaliacao": "veja {{clinica}}", "clinica": "Clínica Exemplo"}

    # Act
    resultado = fill_text("{{avaliacao}}", textos)

    # Assert
    assert resultado == "veja {{clinica}}"


def test_deveria_preservar_os_marcadores_de_pagina_para_o_formato_resolver() -> None:
    # Arrange
    textos = {"clinica": "Clínica Exemplo"}

    # Act
    resultado = fill_text("{{clinica}} - Página {{pagina}} de {{total_paginas}}", textos)

    # Assert
    assert resultado == "Clínica Exemplo - Página {{pagina}} de {{total_paginas}}"


def test_deveria_separar_as_quebras_de_linha_do_valor_em_linhas() -> None:
    # Arrange
    texto = "primeira\r\nsegunda\nterceira"

    # Act
    linhas = split_lines(texto)

    # Assert
    assert linhas == ["primeira", "segunda", "terceira"]


def test_deveria_devolver_uma_linha_vazia_quando_o_texto_e_vazio() -> None:
    # Arrange / Act
    linhas = split_lines("")

    # Assert
    assert linhas == [""]


# endregion


# region Escape de marcação
def test_deveria_entregar_como_texto_literal_a_marcacao_que_vem_no_valor() -> None:
    # Arrange
    valor = '<img src="file:///segredo.png"/> <font size="99">x</font> A & B'

    # Act
    escapado = escape_markup(valor)

    # Assert
    assert "<" not in escapado
    assert ">" not in escapado
    assert escapado == (
        '&lt;img src="file:///segredo.png"/&gt; &lt;font size="99"&gt;x&lt;/font&gt; A &amp; B'
    )


def test_deveria_manter_intacto_o_texto_sem_caracteres_especiais() -> None:
    # Arrange
    texto = "Avaliação funcional concluída."

    # Act
    escapado = escape_markup(texto)

    # Assert
    assert escapado == texto


# endregion


# region Marcadores com espaços e de página
def test_deveria_trocar_o_marcador_com_espacos_dentro_das_chaves() -> None:
    # Arrange
    textos = {"clinica": "Clínica Exemplo"}

    # Act
    resultado = fill_text("{{ clinica }}", textos)

    # Assert
    assert resultado == "Clínica Exemplo"


def test_deveria_trocar_os_marcadores_de_pagina_pelo_numero_e_pelo_total() -> None:
    # Arrange
    texto = "Página {{pagina}} de {{ total_paginas }}"

    # Act
    resultado = fill_page_markers(texto, page=2, total=5)

    # Assert
    assert resultado == "Página 2 de 5"


def test_deveria_separar_o_texto_dos_marcadores_de_pagina_na_ordem() -> None:
    # Arrange
    texto = "Página {{pagina}} de {{total_paginas}}."

    # Act
    partes = split_page_markers(texto)

    # Assert
    assert partes == [
        ("text", "Página "),
        ("marker", "pagina"),
        ("text", " de "),
        ("marker", "total_paginas"),
        ("text", "."),
    ]


def test_deveria_devolver_uma_unica_parte_de_texto_quando_nao_ha_marcador_de_pagina() -> None:
    # Arrange / Act
    partes = split_page_markers("Sem marcador")

    # Assert
    assert partes == [("text", "Sem marcador")]


# endregion
