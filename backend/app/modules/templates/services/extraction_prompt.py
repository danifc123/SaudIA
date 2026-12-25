"""Prompt de extração do modelo e leitura da resposta da IA. Nunca registra prompt nem resposta."""

import json
import re

from pydantic import ValidationError

from app.modules.templates.schemas.structure import TemplateStructure
from app.shared.ai.base import AIAttachment, AIMessage, AIRequest
from app.shared.ai.errors import AIInvalidResponseError

MAX_TOKENS = 12000
TIMEOUT_SECONDS = 120.0
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)

_SYSTEM = """Você analisa páginas de um modelo de laudo de saúde e descreve sua estrutura em JSON.

Regras:
- Responda somente com um objeto JSON válido, sem texto fora dele, no formato do esquema.
- Use "schema_version": 2.
- Reproduza o layout: formato e margens da página, fontes, tamanhos e cores, e a ordem dos blocos
  (título, texto, tabela, imagem como o logo, linha divisória).
- Reproduza o estilo visual: cor de fundo, bordas (cor, espessura, lados), espaçamentos e
  recuos internos dos blocos; nas tabelas, cor do cabeçalho, grade, faixas alternadas, pesos e
  alinhamento das colunas; nas divisórias, cor e espessura.
- Elementos que se repetem em todas as páginas (logo, nome da clínica, número de página) vão em
  "page.header" (cabeçalho) e "page.footer" (rodapé), não no corpo. Use os marcadores {{pagina}} e
  {{total_paginas}} para a numeração.
- Blocos lado a lado (por exemplo logo ao lado do nome) viram um bloco "row" com 2 ou 3 células.
- Em blocos de imagem, omita "asset_id": os arquivos de imagem são tratados pelo sistema.
- Texto que é sempre igual em qualquer laudo (nome da clínica, títulos, rodapé fixo) vira campo
  "fixed" com o valor; cite-o no bloco com {{id_do_campo}}.
- Tudo o que muda de pessoa para pessoa (nome, datas, resultados, observações, conclusões) vira
  campo "variable" com uma instrução curta dizendo o que preencher.
- Nunca copie valores de exemplo, nomes de pessoas ou dados preenchidos para campos variáveis:
  use só a instrução.
- Identificadores em minúsculas, números e sublinhado, começando por letra.

Esquema JSON esperado:
"""


def build_request(images: list[bytes]) -> AIRequest:
    """Monta o pedido de extração com uma imagem por página. Retorna o AIRequest."""
    schema = json.dumps(TemplateStructure.model_json_schema(), ensure_ascii=False)
    return AIRequest(
        system=_SYSTEM + schema,
        messages=(AIMessage("user", "Extraia a estrutura deste modelo de laudo."),),
        attachments=tuple(AIAttachment(image, "image/png") for image in images),
        response_format="json",
        max_tokens=MAX_TOKENS,
        timeout=TIMEOUT_SECONDS,
    )


def parse_structure(text: str) -> TemplateStructure:
    """Lê e valida a estrutura devolvida pela IA.

    Levanta AIInvalidResponseError (sem citar o texto) se não for JSON no formato.
    """
    try:
        data = json.loads(_FENCE.sub("", text.strip()))
        _drop_asset_ids(data)
        return TemplateStructure.model_validate(data)
    except (ValueError, ValidationError):
        raise AIInvalidResponseError() from None


def _drop_asset_ids(node: object) -> None:
    """Remove, em qualquer nível, o `asset_id` do JSON da IA.

    Os arquivos de imagem são ligados pelo sistema; a IA nunca escolhe um deles.
    """
    if isinstance(node, dict):
        node.pop("asset_id", None)
        for value in node.values():
            _drop_asset_ids(value)
    elif isinstance(node, list):
        for item in node:
            _drop_asset_ids(item)
