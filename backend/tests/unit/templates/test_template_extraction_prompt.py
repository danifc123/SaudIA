import json

import pytest

from app.modules.templates.services.extraction_prompt import build_request, parse_structure
from app.shared.ai.errors import AIInvalidResponseError

PNG = b"\x89PNG\r\n\x1a\n imagem ficticia"
ESTRUTURA = {
    "schema_version": 1,
    "blocks": [{"type": "text", "id": "t", "text": "{{campo}}"}],
    "fields": [{"id": "campo", "label": "Campo", "kind": "variable", "instruction": "Preencher"}],
}


def test_deveria_enviar_so_as_imagens_das_paginas_e_pedir_json() -> None:
    # Arrange
    imagens = [PNG, PNG + b"2"]

    # Act
    pedido = build_request(imagens)

    # Assert
    assert [a.data for a in pedido.attachments] == imagens
    assert all(a.mime_type == "image/png" for a in pedido.attachments)
    assert pedido.response_format == "json"
    assert len(pedido.messages) == 1


def test_deveria_incluir_o_formato_esperado_e_a_regra_de_nunca_copiar_valores_de_exemplo() -> None:
    # Act
    pedido = build_request([PNG])

    # Assert
    assert "schema_version" in (pedido.system or "")
    assert "nunca copie" in (pedido.system or "").lower()


def test_deveria_ler_a_estrutura_da_resposta_mesmo_dentro_de_bloco_de_codigo() -> None:
    # Arrange
    texto = "```json\n" + json.dumps(ESTRUTURA) + "\n```"

    # Act
    estrutura = parse_structure(texto)

    # Assert
    assert estrutura.fields[0].id == "campo"


@pytest.mark.parametrize(
    "texto",
    [
        "isto nao e json",
        "[1, 2]",
        json.dumps({"schema_version": 1}),
        json.dumps({**ESTRUTURA, "schema_version": 2}),
    ],
)
def test_deveria_tratar_resposta_fora_do_formato_como_resposta_invalida_sem_vazar_o_texto(
    texto: str,
) -> None:
    # Act
    with pytest.raises(AIInvalidResponseError) as erro:
        parse_structure(texto)

    # Assert
    assert texto not in str(erro.value)
