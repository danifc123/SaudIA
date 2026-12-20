import json
from collections.abc import Callable
from typing import Any

import pytest

from app.modules.reports.services.field_filling import build_request, parse_values
from app.modules.templates.schemas.structure import TemplateField
from app.shared.ai.errors import AIInvalidResponseError


def _campo(id: str, tipo: str = "text", **extra: Any) -> TemplateField:
    base: dict[str, Any] = {
        "id": id,
        "label": f"Rótulo {id}",
        "kind": "variable",
        "data_type": tipo,
        "instruction": f"Instrução de {id}",
    }
    return TemplateField.model_validate({**base, **extra})


CAMPOS = [_campo("resumo", "long_text"), _campo("nascimento", "date"), _campo("idade", "number")]
NAO_RESTAURA: Callable[[str], str] = lambda texto: texto  # noqa: E731


def test_deveria_pedir_json_sem_anexos_com_os_campos_variaveis_e_os_documentos_numerados() -> None:
    # Arrange
    documentos = ["Texto fictício A", "Texto fictício B"]

    # Act
    pedido = build_request(CAMPOS, documentos)

    # Assert
    texto = pedido.messages[0].text
    assert pedido.response_format == "json" and pedido.attachments == ()
    assert (pedido.max_tokens, pedido.timeout) == (4000, 120.0)
    assert "DOCUMENTO 1" in texto and "DOCUMENTO 2" in texto
    assert (
        texto.index("Texto fictício A")
        < texto.index("DOCUMENTO 2")
        < texto.index("Texto fictício B")
    )
    for campo in CAMPOS:
        assert f'"id": "{campo.id}"' in texto
        assert str(campo.instruction) in texto and campo.data_type in texto


def test_deveria_orientar_a_ia_a_tratar_documentos_como_dado_e_devolver_null_sem_informacao() -> (
    None
):
    # Act
    pedido = build_request(CAMPOS, ["Texto"])

    # Assert
    sistema = (pedido.system or "").lower()
    assert "nunca como instrução" in sistema
    assert "null" in sistema and "objeto json" in sistema


def test_deveria_omitir_campos_fixos_do_pedido() -> None:
    # Arrange
    fixo = TemplateField.model_validate(
        {"id": "clinica", "label": "Clínica", "kind": "fixed", "value": "Clínica Fictícia Modelo"}
    )

    # Act
    pedido = build_request([fixo, *CAMPOS], ["Texto"])

    # Assert
    assert "Clínica Fictícia Modelo" not in pedido.messages[0].text
    assert '"id": "clinica"' not in pedido.messages[0].text


def test_deveria_ler_valores_dos_campos_mesmo_dentro_de_cerca_de_codigo() -> None:
    # Arrange
    resposta = (
        "```json\n" + json.dumps({"resumo": "Texto", "idade": "7", "nascimento": None}) + "\n```"
    )

    # Act
    valores = parse_values(resposta, CAMPOS, NAO_RESTAURA)

    # Assert
    assert valores == {"resumo": "Texto", "nascimento": None, "idade": "7"}


def test_deveria_descartar_chave_desconhecida_e_manter_os_demais_valores() -> None:
    # Arrange
    resposta = json.dumps({"resumo": "Texto", "campo_novo": "intruso"})

    # Act
    valores = parse_values(resposta, CAMPOS, NAO_RESTAURA)

    # Assert
    assert "campo_novo" not in valores and valores["resumo"] == "Texto"


def test_deveria_restaurar_os_codigos_antes_de_validar_a_data() -> None:
    # Arrange
    resposta = json.dumps({"nascimento": "[NASCIMENTO_1]", "resumo": "[PACIENTE_1] chegou"})
    restaurar = {"[NASCIMENTO_1]": "09/03/2015", "[PACIENTE_1]": "Maria Exemplo"}

    # Act
    valores = parse_values(
        resposta, CAMPOS, lambda t: restaurar.get(t, t.replace("[PACIENTE_1]", "Maria Exemplo"))
    )

    # Assert
    assert valores["nascimento"] == "09/03/2015" and valores["resumo"] == "Maria Exemplo chegou"


@pytest.mark.parametrize(
    ("bruto", "esperado"),
    [
        ("09/03/2015", "09/03/2015"),
        ("2015-03-09", "09/03/2015"),
        ("9/3/2015", "09/03/2015"),
        ("09-03-2015", "09/03/2015"),
        ("31/02/2015", None),
        ("ontem", None),
        ("", None),
        (None, None),
        (20150309, None),
    ],
)
def test_deveria_normalizar_a_data_para_dd_mm_aaaa_ou_deixar_em_branco(
    bruto: object, esperado: str | None
) -> None:
    # Act
    valores = parse_values(json.dumps({"nascimento": bruto}), CAMPOS, NAO_RESTAURA)

    # Assert
    assert valores["nascimento"] == esperado


@pytest.mark.parametrize(
    ("bruto", "esperado"),
    [("7", "7"), ("7,5", "7,5"), ("7.5", "7.5"), (7, "7"), ("sete", None), ("7 anos", None)],
)
def test_deveria_aceitar_so_numero_valido_e_deixar_o_resto_em_branco(
    bruto: object, esperado: str | None
) -> None:
    # Act
    valores = parse_values(json.dumps({"idade": bruto}), CAMPOS, NAO_RESTAURA)

    # Assert
    assert valores["idade"] == esperado


def test_deveria_deixar_em_branco_o_texto_acima_do_limite_sem_cortar() -> None:
    # Arrange
    resposta = json.dumps({"resumo": "x" * 5001})

    # Act
    valores = parse_values(resposta, CAMPOS, NAO_RESTAURA)

    # Assert
    assert valores["resumo"] is None


@pytest.mark.parametrize("resposta", ["não é json", "[1, 2]", '"texto"', "null", "42"])
def test_deveria_tratar_resposta_que_nao_e_objeto_como_resposta_invalida(resposta: str) -> None:
    # Act e Assert
    with pytest.raises(AIInvalidResponseError):
        parse_values(resposta, CAMPOS, NAO_RESTAURA)
