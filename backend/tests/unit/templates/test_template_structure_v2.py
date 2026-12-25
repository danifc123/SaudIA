"""Estrutura v2 do modelo: propriedades visuais, tabela, cabeçalho, linhas e imagens."""

import copy
from typing import Any

import pytest
from pydantic import ValidationError

from app.modules.templates.schemas.structure import MAX_BLOCKS, TemplateStructure


def _estrutura(versao: int = 2) -> dict[str, Any]:
    return {
        "schema_version": versao,
        "styles": {
            "fonts": {"corpo": {"family": "Arial", "size_pt": 11, "color": "#222222"}},
        },
        "blocks": [
            {"type": "heading", "id": "titulo", "text": "Laudo", "font": "corpo"},
            {"type": "text", "id": "parecer", "text": "{{avaliacao}}"},
        ],
        "fields": [
            {
                "id": "avaliacao",
                "label": "Avaliação",
                "kind": "variable",
                "data_type": "long_text",
                "instruction": "Resumir a avaliação",
            }
        ],
    }


# region Versão e compatibilidade
def test_deveria_aceitar_estrutura_na_versao_2() -> None:
    # Arrange
    dados = _estrutura(versao=2)

    # Act
    estrutura = TemplateStructure.model_validate(dados)

    # Assert
    assert estrutura.schema_version == 2


def test_deveria_aceitar_estrutura_antiga_da_versao_1_sem_nenhuma_propriedade_nova() -> None:
    # Arrange
    dados = _estrutura(versao=1)

    # Act
    estrutura = TemplateStructure.model_validate(dados)
    volta = TemplateStructure.model_validate(estrutura.model_dump(mode="json"))

    # Assert
    assert volta == estrutura
    assert estrutura.blocks[0].background is None
    assert estrutura.blocks[0].border is None


def test_deveria_recusar_versao_3_do_formato() -> None:
    # Arrange
    dados = _estrutura(versao=3)

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


# endregion


# region Propriedades comuns dos blocos
def test_deveria_aceitar_bloco_com_fundo_borda_espacamento_e_preenchimento() -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"][1] |= {
        "background": "#EEF2F7",
        "border": {"color": "#1A5276", "width_pt": 0.5, "sides": ["bottom"]},
        "space_before_mm": 4,
        "space_after_mm": 2.5,
        "padding_mm": 3,
    }

    # Act
    bloco = TemplateStructure.model_validate(dados).blocks[1]

    # Assert
    assert bloco.background == "#EEF2F7"
    assert bloco.border is not None
    assert bloco.border.sides == ["bottom"]
    assert (bloco.space_before_mm, bloco.space_after_mm, bloco.padding_mm) == (4, 2.5, 3)


def test_deveria_usar_os_quatro_lados_quando_a_borda_nao_informa_lados() -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"][1]["border"] = {"color": "#000000", "width_pt": 1}

    # Act
    bloco = TemplateStructure.model_validate(dados).blocks[1]

    # Assert
    assert bloco.border is not None
    assert bloco.border.sides == ["top", "right", "bottom", "left"]


@pytest.mark.parametrize(
    "alteracao",
    [
        {"background": "azul"},
        {"background": "#12345"},
        {"space_before_mm": -1},
        {"space_after_mm": 51},
        {"padding_mm": 31},
        {"border": {"color": "azul", "width_pt": 1}},
        {"border": {"color": "#000000", "width_pt": 0.1}},
        {"border": {"color": "#000000", "width_pt": 7}},
        {"border": {"color": "#000000", "width_pt": 1, "sides": ["meio"]}},
        {"border": {"color": "#000000", "width_pt": 1, "sides": ["top", "top"]}},
        {"border": {"color": "#000000", "width_pt": 1, "sides": []}},
        {"cor_inventada": "#000000"},
    ],
)
def test_deveria_recusar_propriedade_visual_invalida_do_bloco(alteracao: dict[str, Any]) -> None:
    # Arrange
    dados = copy.deepcopy(_estrutura())
    dados["blocks"][1] |= alteracao

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


# endregion


# region Tabela e divisória
def _com_tabela(**extra: Any) -> dict[str, Any]:
    dados = _estrutura()
    dados["blocks"].append(
        {
            "type": "table",
            "id": "tabela",
            "columns": ["Área", "Resultado", "Observação"],
            "rows": [["Motricidade", "{{avaliacao}}", ""]],
        }
        | extra
    )
    return dados


def test_deveria_aceitar_tabela_com_estilo_de_cabecalho_grade_listras_e_larguras() -> None:
    # Arrange
    dados = _com_tabela(
        header_fill="#1A5276",
        header_font="corpo",
        grid={"color": "#CCCCCC", "width_pt": 0.5},
        stripe_fill="#F4F6F7",
        column_weights=[2, 3, 1],
        column_align=["left", "center", "right"],
    )

    # Act
    tabela = TemplateStructure.model_validate(dados).blocks[2]

    # Assert
    assert tabela.header_fill == "#1A5276"
    assert tabela.column_weights == [2, 3, 1]
    assert tabela.column_align == ["left", "center", "right"]


@pytest.mark.parametrize(
    "alteracao",
    [
        {"column_weights": [1, 2]},
        {"column_weights": [1, 2, 3, 4]},
        {"column_weights": [1, 0, 1]},
        {"column_weights": [1, 21, 1]},
        {"column_align": ["left", "center"]},
        {"column_align": ["left", "center", "meio"]},
        {"header_font": "fonte_inexistente"},
        {"header_fill": "cinza"},
        {"stripe_fill": "#12"},
        {"grid": {"color": "#CCCCCC", "width_pt": 9}},
    ],
)
def test_deveria_recusar_estilo_de_tabela_invalido(alteracao: dict[str, Any]) -> None:
    # Arrange
    dados = _com_tabela(**alteracao)

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


def test_deveria_aceitar_divisoria_com_cor_e_espessura() -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"].append(
        {"type": "divider", "id": "linha", "color": "#1A5276", "thickness_pt": 1.5}
    )

    # Act
    divisoria = TemplateStructure.model_validate(dados).blocks[2]

    # Assert
    assert divisoria.color == "#1A5276"
    assert divisoria.thickness_pt == 1.5


@pytest.mark.parametrize(
    "alteracao", [{"color": "verde"}, {"thickness_pt": 0}, {"thickness_pt": 7}]
)
def test_deveria_recusar_divisoria_invalida(alteracao: dict[str, Any]) -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"].append({"type": "divider", "id": "linha"} | alteracao)

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


# endregion


# region Imagem, cabeçalho e rodapé
def _com_cabecalho(**pagina: Any) -> dict[str, Any]:
    dados = _estrutura()
    dados["page"] = pagina
    return dados


def test_deveria_aceitar_bloco_de_imagem_com_e_sem_identificador_de_arquivo() -> None:
    # Arrange
    dados = _estrutura()
    arquivo = "6f1c2b9e-1d2a-4c5e-9a43-0b8f7d6e5a41"
    dados["blocks"] += [
        {"type": "image", "id": "logo", "role": "logo", "width_mm": 30, "height_mm": 15},
        {
            "type": "image",
            "id": "selo",
            "width_mm": 20,
            "height_mm": 20,
            "asset_id": arquivo,
        },
    ]

    # Act
    logo, selo = TemplateStructure.model_validate(dados).blocks[2:]

    # Assert
    assert logo.asset_id is None
    assert str(selo.asset_id) == arquivo


def test_deveria_recusar_identificador_de_arquivo_que_nao_e_uuid() -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"].append(
        {"type": "image", "id": "logo", "width_mm": 30, "height_mm": 15, "asset_id": "logo.png"}
    )

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


def test_deveria_aceitar_cabecalho_e_rodape_com_marcadores_de_pagina() -> None:
    # Arrange
    dados = _com_cabecalho(
        header=[{"type": "heading", "id": "cab_titulo", "text": "Clínica Exemplo"}],
        footer=[
            {"type": "text", "id": "rod_pagina", "text": "Página {{pagina}} de {{total_paginas}}"}
        ],
        header_pages="first",
    )

    # Act
    pagina = TemplateStructure.model_validate(dados).page

    # Assert
    assert [b.id for b in pagina.header] == ["cab_titulo"]
    assert [b.id for b in pagina.footer] == ["rod_pagina"]
    assert pagina.header_pages == "first"


def test_deveria_repetir_o_cabecalho_em_todas_as_paginas_por_padrao() -> None:
    # Arrange
    dados = _estrutura()

    # Act
    pagina = TemplateStructure.model_validate(dados).page

    # Assert
    assert pagina.header == [] and pagina.footer == []
    assert pagina.header_pages == "all"


def test_deveria_recusar_marcador_de_pagina_no_corpo() -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"].append({"type": "text", "id": "num", "text": "Página {{pagina}}"})

    # Act
    with pytest.raises(ValidationError) as erro:
        TemplateStructure.model_validate(dados)

    # Assert
    assert "pagina" in str(erro.value)


def test_deveria_recusar_campo_do_modelo_com_identificador_de_marcador_reservado() -> None:
    # Arrange
    dados = _estrutura()
    dados["fields"].append({"id": "pagina", "label": "Página", "kind": "fixed", "value": "1"})

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


@pytest.mark.parametrize(
    "bloco",
    [
        {"type": "text", "id": "titulo", "text": "repetido do corpo"},
        {"type": "text", "id": "novo", "text": "{{campo_fantasma}}"},
        {"type": "text", "id": "novo", "text": "x", "font": "fonte_inexistente"},
        {"type": "table", "id": "novo", "columns": ["a"], "rows": []},
    ],
)
def test_deveria_recusar_bloco_invalido_no_cabecalho(bloco: dict[str, Any]) -> None:
    # Arrange
    dados = _com_cabecalho(header=[bloco])

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


def test_deveria_recusar_valor_invalido_em_header_pages() -> None:
    # Arrange
    dados = _com_cabecalho(header_pages="par")

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


# endregion


# region Linha com células
def _linha(*celulas: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {"type": "row", "id": "cabecalho", "cells": list(celulas)} | extra


def _celula(*blocos: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {"blocks": list(blocos)} | extra


_LOGO = {"type": "image", "id": "logo", "role": "logo", "width_mm": 30, "height_mm": 15}
_CLINICA = {"type": "text", "id": "clinica", "text": "Clínica Exemplo"}
_ENDERECO = {"type": "text", "id": "endereco", "text": "Rua Fictícia, 100"}


def test_deveria_aceitar_logo_e_dados_da_clinica_lado_a_lado() -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"].insert(
        0,
        _linha(
            _celula(_LOGO, weight=1, valign="middle"),
            _celula(_CLINICA, _ENDERECO, weight=3),
            background="#F4F6F7",
        ),
    )

    # Act
    linha = TemplateStructure.model_validate(dados).blocks[0]

    # Assert
    assert linha.type == "row"
    assert [c.weight for c in linha.cells] == [1, 3]
    assert linha.cells[0].valign == "middle"
    assert linha.cells[1].valign == "top"
    assert [b.id for b in linha.cells[1].blocks] == ["clinica", "endereco"]


def test_deveria_aceitar_linha_no_cabecalho_da_pagina() -> None:
    # Arrange
    dados = _estrutura()
    dados["page"] = {"header": [_linha(_celula(_LOGO), _celula(_CLINICA))]}

    # Act
    cabecalho = TemplateStructure.model_validate(dados).page.header

    # Assert
    assert cabecalho[0].type == "row"


@pytest.mark.parametrize(
    "celulas",
    [
        [_celula(_CLINICA)],
        [_celula(_CLINICA)] * 4,
        [_celula(_CLINICA), _celula()],
        [_celula(_CLINICA, weight=0), _celula(_CLINICA)],
        [_celula(_CLINICA, weight=11), _celula(_CLINICA)],
        [_celula(_CLINICA, valign="meio"), _celula(_CLINICA)],
        [_celula({"type": "table", "id": "t", "columns": ["a"], "rows": []}), _celula(_CLINICA)],
        [_celula(_linha(_celula(_CLINICA), _celula(_CLINICA))), _celula(_CLINICA)],
    ],
)
def test_deveria_recusar_linha_com_celulas_invalidas(celulas: list[dict[str, Any]]) -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"].insert(0, _linha(*celulas))

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


# endregion


# region Percurso, identificadores de arquivo e limites
_ARQUIVO_A = "6f1c2b9e-1d2a-4c5e-9a43-0b8f7d6e5a41"
_ARQUIVO_B = "0a9b8c7d-6e5f-4a3b-8c2d-1e0f9a8b7c6d"


def _texto(identificador: str, texto: str = "x") -> dict[str, Any]:
    return {"type": "text", "id": identificador, "text": texto}


def _imagem(identificador: str, asset_id: str | None = None) -> dict[str, Any]:
    imagem: dict[str, Any] = {
        "type": "image",
        "id": identificador,
        "width_mm": 10,
        "height_mm": 10,
    }
    if asset_id is not None:
        imagem["asset_id"] = asset_id
    return imagem


def test_deveria_percorrer_os_blocos_em_ordem_de_documento_com_os_das_celulas() -> None:
    # Arrange
    dados = _estrutura()
    dados["page"] = {"header": [_linha(_celula(_texto("a")), _celula(_texto("b")))]}
    dados["blocks"] = [_texto("c"), _linha(_celula(_texto("d")), _celula(_texto("e")), id="l2")]
    dados["page"]["footer"] = [_texto("f")]

    # Act
    ids = [b.id for b in TemplateStructure.model_validate(dados).walk_blocks()]

    # Assert
    assert ids == ["cabecalho", "a", "b", "c", "l2", "d", "e", "f"]


def test_deveria_listar_os_arquivos_usados_pelos_blocos_de_imagem_sem_repetir() -> None:
    # Arrange
    dados = _estrutura()
    dados["page"] = {"header": [_linha(_celula(_imagem("logo", _ARQUIVO_A)), _celula(_texto("a")))]}
    dados["blocks"] = [_imagem("selo", _ARQUIVO_B), _imagem("outro", _ARQUIVO_A), _imagem("vazio")]

    # Act
    arquivos = TemplateStructure.model_validate(dados).asset_ids()

    # Assert
    assert [str(a) for a in arquivos] == [_ARQUIVO_A, _ARQUIVO_B]


@pytest.mark.parametrize(
    "bloco_dentro_da_celula",
    [
        _texto("titulo"),  # repete o id de um bloco do corpo
        _texto("a"),  # repete o id de outra célula
        _texto("novo", "{{campo_fantasma}}"),
        {"type": "text", "id": "novo", "text": "x", "font": "fonte_inexistente"},
    ],
)
def test_deveria_recusar_bloco_invalido_dentro_de_celula(
    bloco_dentro_da_celula: dict[str, Any],
) -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"].append(_linha(_celula(_texto("a")), _celula(bloco_dentro_da_celula)))

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


def test_deveria_aceitar_marcador_de_pagina_so_em_linha_do_rodape() -> None:
    # Arrange
    linha = _linha(_celula(_texto("a", "{{pagina}}")), _celula(_texto("b", "{{total_paginas}}")))
    no_rodape = _estrutura() | {"page": {"footer": [linha]}}
    no_corpo = _estrutura()
    no_corpo["blocks"].append(linha)

    # Act
    estrutura = TemplateStructure.model_validate(no_rodape)

    # Assert
    assert len(estrutura.page.footer) == 1
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(no_corpo)


def test_deveria_contar_os_blocos_das_celulas_no_limite_de_blocos() -> None:
    # Arrange
    def com(corpo: int) -> dict[str, Any]:
        dados = _estrutura()
        dados["fields"] = []
        textos = [_texto(f"t{i}") for i in range(corpo)]
        linha = _linha(_celula(_texto("a")), _celula(_texto("b")))
        dados["blocks"] = [*textos, linha]  # a linha conta 1, e as duas células, mais 2
        return dados

    # Act
    no_limite = TemplateStructure.model_validate(com(MAX_BLOCKS - 3))

    # Assert
    assert len(list(no_limite.walk_blocks())) == MAX_BLOCKS
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(com(MAX_BLOCKS - 2))


def test_deveria_contar_cabecalho_e_rodape_no_limite_de_blocos() -> None:
    # Arrange
    dados = _estrutura()
    dados["fields"] = []
    dados["blocks"] = [_texto(f"t{i}") for i in range(MAX_BLOCKS)]
    dados["page"] = {"header": [_texto("cab")]}

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


# endregion
