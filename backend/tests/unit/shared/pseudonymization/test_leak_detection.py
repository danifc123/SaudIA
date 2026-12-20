from datetime import date

from app.shared.pseudonymization import Pseudonymizer, Subject

SUJEITO = Subject("Maria Exemplo Silva", "0123", date(2015, 3, 9))


def test_deveria_nao_acusar_vazamento_em_texto_ja_pseudonimizado() -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(SUJEITO)
    enviado = pseudonimizador.apply("Maria Exemplo Silva, ficha 0123, nasceu em 09/03/2015.")

    # Act
    resultado = pseudonimizador.leaked(enviado)

    # Assert
    assert resultado is False


def test_deveria_acusar_vazamento_quando_o_nome_completo_ainda_esta_no_texto() -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(SUJEITO)

    # Act
    resultado = pseudonimizador.leaked("Relato sobre MARIA exemplo   silva na sessão.")

    # Assert
    assert resultado is True


def test_deveria_acusar_vazamento_quando_o_numero_do_paciente_ainda_esta_no_texto() -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(SUJEITO)

    # Act
    resultado = pseudonimizador.leaked("Ficha 0123 anexada.")

    # Assert
    assert resultado is True


def test_deveria_nao_acusar_vazamento_quando_numero_aparece_dentro_de_outro_numero() -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(SUJEITO)

    # Act
    resultado = pseudonimizador.leaked("Protocolo 90123 e 01234.")

    # Assert
    assert resultado is False


def test_deveria_nao_acusar_vazamento_sem_numero_cadastrado_do_paciente() -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(Subject("Maria Exemplo Silva"))

    # Act
    resultado = pseudonimizador.leaked("Protocolo 0123 em sala 4.")

    # Assert
    assert resultado is False


def test_deveria_acusar_vazamento_quando_so_uma_parte_do_nome_ainda_esta_no_texto() -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(SUJEITO)

    # Act
    resultado = pseudonimizador.leaked("A mãe de Exemplo relatou melhora.")

    # Assert
    assert resultado is True


def test_deveria_acusar_vazamento_quando_a_data_de_nascimento_ainda_esta_no_texto() -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(SUJEITO)

    # Act
    resultado = pseudonimizador.leaked("Nascimento: 9 de março de 2015.")

    # Assert
    assert resultado is True


def test_deveria_nao_acusar_vazamento_de_particula_do_nome_em_texto_comum() -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(Subject("Maria da Silva"))

    # Act
    resultado = pseudonimizador.leaked("Atividade de coordenação da sessão.")

    # Assert
    assert resultado is False
