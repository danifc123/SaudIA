"""Estruturas de modelo fictícias para os testes do exportador."""

from typing import Any

from app.modules.templates.schemas.structure import TemplateStructure

CAMPO_VARIAVEL: dict[str, Any] = {
    "id": "avaliacao",
    "label": "Avaliação",
    "kind": "variable",
    "data_type": "long_text",
    "instruction": "Resumir a avaliação",
}


def montar_estrutura(
    blocks: list[dict[str, Any]] | None = None,
    *,
    fields: list[dict[str, Any]] | None = None,
    page: dict[str, Any] | None = None,
    styles: dict[str, Any] | None = None,
) -> TemplateStructure:
    """Monta e valida uma estrutura v2 fictícia (padrão: um parágrafo com o campo variável)."""
    dados: dict[str, Any] = {
        "schema_version": 2,
        "blocks": blocks or [{"type": "text", "id": "parecer", "text": "{{avaliacao}}"}],
        "fields": fields if fields is not None else [CAMPO_VARIAVEL],
    }
    if page is not None:
        dados["page"] = page
    if styles is not None:
        dados["styles"] = styles
    return TemplateStructure.model_validate(dados)
