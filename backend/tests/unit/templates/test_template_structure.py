import copy
from typing import Any

import pytest
from pydantic import ValidationError

from app.modules.templates.schemas.structure import (
    MAX_BLOCKS,
    MAX_FIELDS,
    MAX_TEXT_LENGTH,
    TemplateStructure,
)


def _estrutura() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "page": {
            "size": "A4",
            "orientation": "portrait",
            "margins_mm": {"top": 20, "right": 20, "bottom": 20, "left": 20},
        },
        "styles": {
            "fonts": {
                "corpo": {
                    "family": "Arial",
                    "size_pt": 11,
                    "bold": False,
                    "italic": False,
                    "color": "#222222",
                }
            },
            "colors": {"destaque": "#1A5276"},
        },
        "blocks": [
            {
                "type": "image",
                "id": "logo",
                "role": "logo",
                "width_mm": 30,
                "height_mm": 15,
                "align": "left",
            },
            {
                "type": "heading",
                "id": "titulo",
                "level": 1,
                "text": "Laudo de Avaliação",
                "font": "corpo",
            },
            {"type": "text", "id": "intro", "text": "Instituição: {{clinica}}", "font": "corpo"},
            {"type": "text", "id": "parecer", "text": "{{avaliacao_geral}}"},
            {"type": "divider", "id": "linha"},
            {
                "type": "table",
                "id": "tabela",
                "columns": ["Área", "Resultado"],
                "rows": [["Motricidade", "{{resultado_motricidade}}"]],
            },
        ],
        "fields": [
            {"id": "clinica", "label": "Clínica", "kind": "fixed", "value": "Clínica Exemplo"},
            {
                "id": "avaliacao_geral",
                "label": "Avaliação geral",
                "kind": "variable",
                "data_type": "long_text",
                "instruction": "Resumir a avaliação geral do paciente",
            },
            {
                "id": "resultado_motricidade",
                "label": "Motricidade",
                "kind": "variable",
                "instruction": "Resultado de motricidade",
            },
        ],
    }


def test_deveria_aceitar_estrutura_valida_e_devolve_la_igual_na_ida_e_volta() -> None:
    # Arrange
    dados = _estrutura()

    # Act
    estrutura = TemplateStructure.model_validate(dados)
    volta = TemplateStructure.model_validate(estrutura.model_dump(mode="json"))

    # Assert
    assert volta == estrutura
    assert [b.id for b in estrutura.blocks][:2] == ["logo", "titulo"]


def test_deveria_recusar_versao_de_formato_desconhecida() -> None:
    # Arrange
    dados = _estrutura() | {"schema_version": 99}

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


def test_deveria_recusar_bloco_que_referencia_campo_inexistente_citando_o_campo() -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"].append({"type": "text", "id": "extra", "text": "{{campo_fantasma}}"})

    # Act
    with pytest.raises(ValidationError) as erro:
        TemplateStructure.model_validate(dados)

    # Assert
    assert "campo_fantasma" in str(erro.value)


def test_deveria_recusar_referencia_a_campo_inexistente_dentro_de_tabela() -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"][-1]["rows"].append(["x", "{{nao_existe}}"])

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


def test_deveria_recusar_identificador_de_bloco_repetido() -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"][3]["id"] = "intro"

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


def test_deveria_recusar_identificador_de_campo_repetido() -> None:
    # Arrange
    dados = _estrutura()
    dados["fields"][1]["id"] = "clinica"

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


def test_deveria_recusar_campo_fixo_sem_valor() -> None:
    # Arrange
    dados = _estrutura()
    dados["fields"][0].pop("value")

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


def test_deveria_recusar_campo_variavel_sem_instrucao() -> None:
    # Arrange
    dados = _estrutura()
    dados["fields"][1].pop("instruction")

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


def test_deveria_descartar_o_valor_de_exemplo_de_campo_variavel_e_guardar_so_a_instrucao() -> None:
    # Arrange
    dados = _estrutura()
    dados["fields"][1]["value"] = "Maria Fictícia tem bom desempenho"

    # Act
    estrutura = TemplateStructure.model_validate(dados)

    # Assert
    campo = next(c for c in estrutura.fields if c.id == "avaliacao_geral")
    assert campo.value is None and campo.instruction
    assert "Maria" not in estrutura.model_dump_json()


def test_deveria_recusar_fonte_inexistente_em_um_bloco() -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"][1]["font"] = "nao_definida"

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


def test_deveria_recusar_cor_fora_do_formato_hexadecimal() -> None:
    # Arrange
    dados = _estrutura()
    dados["styles"]["colors"]["destaque"] = "vermelho"

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


def test_deveria_recusar_estrutura_com_mais_blocos_que_o_limite() -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"] = [{"type": "divider", "id": f"l{i}"} for i in range(MAX_BLOCKS + 1)]

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


def test_deveria_recusar_estrutura_com_mais_campos_que_o_limite() -> None:
    # Arrange
    dados = _estrutura()
    dados["blocks"] = []
    dados["fields"] = [
        {"id": f"c{i}", "label": "x", "kind": "fixed", "value": "v"} for i in range(MAX_FIELDS + 1)
    ]

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)


def test_deveria_recusar_texto_maior_que_o_limite() -> None:
    # Arrange
    dados = copy.deepcopy(_estrutura())
    dados["blocks"][2]["text"] = "a" * (MAX_TEXT_LENGTH + 1)

    # Act e Assert
    with pytest.raises(ValidationError):
        TemplateStructure.model_validate(dados)
