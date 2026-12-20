from datetime import date

from app.shared.pseudonymization import Pseudonymizer, Subject

SUJEITO = Subject("Maria Exemplo Silva", "0123", date(2015, 3, 9))


def test_deveria_restaurar_o_nome_completo_do_paciente_no_ciclo_apply_restore() -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(SUJEITO)
    enviado = pseudonimizador.apply("Maria Exemplo Silva chegou cedo.")

    # Act
    resultado = pseudonimizador.restore(enviado)

    # Assert
    assert resultado == "Maria Exemplo Silva chegou cedo."


def test_deveria_restaurar_nome_parcial_como_nome_completo() -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(SUJEITO)

    # Act
    resultado = pseudonimizador.restore("[PACIENTE_1] mostrou avanço.")

    # Assert
    assert resultado == "Maria Exemplo Silva mostrou avanço."


def test_deveria_restaurar_numero_e_nascimento_do_paciente() -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(SUJEITO)

    # Act
    resultado = pseudonimizador.restore("Ficha [IDENTIFICADOR_1], nascida em [NASCIMENTO_1].")

    # Assert
    assert resultado == "Ficha 0123, nascida em 09/03/2015."


def test_deveria_restaurar_generico_com_o_texto_original_do_documento() -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(SUJEITO)
    enviado = pseudonimizador.apply("Mãe: CPF 123.456.789-09 e e-mail Mae@Exemplo.com.br.")

    # Act
    resultado = pseudonimizador.restore(enviado)

    # Assert
    assert resultado == "Mãe: CPF 123.456.789-09 e e-mail Mae@Exemplo.com.br."


def test_deveria_manter_codigo_desconhecido_sem_alteracao() -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(SUJEITO)

    # Act
    resultado = pseudonimizador.restore("Ver [CPF_7] e [PACIENTE_2] e [OUTRO].")

    # Assert
    assert resultado == "Ver [CPF_7] e [PACIENTE_2] e [OUTRO]."


def test_deveria_restaurar_somente_codigos_da_propria_instancia() -> None:
    # Arrange
    primeira = Pseudonymizer(SUJEITO)
    primeira.apply("CPF 123.456.789-09")
    segunda = Pseudonymizer(SUJEITO)

    # Act
    resultado = segunda.restore("CPF [CPF_1]")

    # Assert
    assert resultado == "CPF [CPF_1]"
