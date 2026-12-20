from datetime import date

import pytest

from app.shared.pseudonymization import Pseudonymizer, Subject

MARIA = Subject("Maria Exemplo", "0123", date(2015, 3, 5))


def _aplicar(texto: str, sujeito: Subject = MARIA) -> str:
    return Pseudonymizer(sujeito).apply(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "Avaliação de Maria Exemplo hoje.",
        "Avaliação de MARIA  EXEMPLO hoje.",
        "Avaliação de María Exemplo hoje.",
        "Avaliação de Maria\nExemplo hoje.",
    ],
)
def test_deveria_trocar_o_nome_completo_ignorando_caixa_acento_e_espacos(texto: str) -> None:
    # Arrange e Act
    resultado = _aplicar(texto)

    # Assert
    assert resultado == "Avaliação de [PACIENTE_1] hoje."


def test_deveria_trocar_o_primeiro_nome_citado_sozinho() -> None:
    # Arrange e Act
    resultado = _aplicar("Maria demonstrou atenção. Exemplo de atividade: pintura.")

    # Assert
    assert resultado == "[PACIENTE_1] demonstrou atenção. [PACIENTE_1] de atividade: pintura."


def test_deveria_manter_particulas_e_partes_com_menos_de_tres_letras() -> None:
    # Arrange
    sujeito = Subject("Ana da Silva Li", None, None)

    # Act
    resultado = _aplicar("A casa da vizinha. Ana da Silva Li foi. Li o laudo.", sujeito)

    # Assert
    assert resultado == "A casa da vizinha. [PACIENTE_1] foi. Li o laudo."


def test_deveria_nao_trocar_parte_do_nome_dentro_de_outra_palavra() -> None:
    # Arrange e Act
    resultado = _aplicar("Mariana e Exemplos de tarefas.")

    # Assert
    assert resultado == "Mariana e Exemplos de tarefas."


def test_deveria_trocar_o_numero_de_identificacao_so_quando_isolado() -> None:
    # Arrange e Act
    resultado = _aplicar("Registro 0123 e protocolo 10123, 01234 ou A0123.")

    # Assert
    assert resultado == "Registro [IDENTIFICADOR_1] e protocolo 10123, 01234 ou A0123."


@pytest.mark.parametrize(
    "data",
    [
        "05/03/2015",
        "5/3/2015",
        "05-03-2015",
        "05.03.2015",
        "05/03/15",
        "2015-03-05",
        "5 de março de 2015",
        "05 de Marco de 2015",
    ],
)
def test_deveria_trocar_a_data_de_nascimento_em_cada_formato(data: str) -> None:
    # Arrange e Act
    resultado = _aplicar(f"Nascimento: {data}.")

    # Assert
    assert resultado == "Nascimento: [NASCIMENTO_1]."


def test_deveria_manter_outras_datas_e_numeros_parecidos() -> None:
    # Arrange e Act
    resultado = _aplicar("Consulta em 06/03/2015 e 05/03/2016; código 105/03/2015.")

    # Assert
    assert resultado == "Consulta em 06/03/2015 e 05/03/2016; código 105/03/2015."


def test_deveria_nao_trocar_numero_nem_data_quando_o_paciente_nao_tem() -> None:
    # Arrange
    sujeito = Subject("Maria Exemplo", None, None)

    # Act
    resultado = _aplicar("Registro 0123, nascida em 05/03/2015.", sujeito)

    # Assert
    assert resultado == "Registro 0123, nascida em 05/03/2015."


def test_deveria_preservar_o_texto_fora_dos_identificadores_exatamente() -> None:
    # Arrange
    texto = "Linha 1\n\n  Maria Exemplo   (05/03/2015)\tfim"

    # Act
    resultado = _aplicar(texto)

    # Assert
    assert resultado == "Linha 1\n\n  [PACIENTE_1]   ([NASCIMENTO_1])\tfim"
