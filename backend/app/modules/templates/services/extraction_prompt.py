"""Prompt de extração do modelo e leitura da resposta da IA. Nunca registra prompt nem resposta."""

import json
import re

from pydantic import ValidationError

from app.modules.templates.schemas.structure import TemplateStructure
from app.shared.ai.base import AIAttachment, AIMessage, AIRequest
from app.shared.ai.errors import AIInvalidResponseError

MAX_TOKENS = 8000
TIMEOUT_SECONDS = 120.0
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)

_SYSTEM = """Você analisa páginas de um modelo de laudo de saúde e descreve sua estrutura em JSON.

Regras:
- Responda somente com um objeto JSON válido, sem texto fora dele, no formato do esquema.
- Reproduza o layout: formato e margens da página, fontes, tamanhos e cores, e a ordem dos blocos
  (título, texto, tabela, imagem como o logo, linha divisória).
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
        return TemplateStructure.model_validate(data)
    except (ValueError, ValidationError):
        raise AIInvalidResponseError() from None
