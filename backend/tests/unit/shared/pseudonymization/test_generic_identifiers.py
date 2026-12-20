import pytest

from app.shared.pseudonymization import Pseudonymizer, Subject

SUJEITO = Subject("Maria Exemplo", None, None)


def _pseudonimizador() -> Pseudonymizer:
    return Pseudonymizer(SUJEITO)


@pytest.mark.parametrize("cpf", ["123.456.789-09", "12345678909"])
def test_deveria_trocar_cpf_de_terceiros_formatado_ou_so_com_digitos(cpf: str) -> None:
    # Arrange
    pseudonimizador = _pseudonimizador()

    # Act
    resultado = pseudonimizador.apply(f"A mãe, CPF {cpf}, autorizou.")

    # Assert
    assert resultado == "A mãe, CPF [CPF_1], autorizou."


def test_deveria_trocar_email_ignorando_a_caixa() -> None:
    # Arrange
    pseudonimizador = _pseudonimizador()

    # Act
    resultado = pseudonimizador.apply("Contato: Mae.Ficticia+Escola@Exemplo.com.br, obrigado.")

    # Assert
    assert resultado == "Contato: [EMAIL_1], obrigado."


@pytest.mark.parametrize(
    "telefone",
    ["(11) 98765-4321", "(11) 3456-7890", "98765-4321", "+55 11 98765-4321", "(11)987654321"],
)
def test_deveria_trocar_telefone_brasileiro_em_cada_formato(telefone: str) -> None:
    # Arrange
    pseudonimizador = _pseudonimizador()

    # Act
    resultado = pseudonimizador.apply(f"Telefone {telefone}.")

    # Assert
    assert resultado == "Telefone [TELEFONE_1]."


@pytest.mark.parametrize(
    "texto",
    [
        "Consulta às 14:30 de 12/05/2024.",
        "Protocolo 123456 e sala 12.",
        "Criança de 5 anos, CID F84.0, 3 sessões.",
        "Pontuação 98765 em 4321 tentativas.",
    ],
)
def test_deveria_manter_numeros_comuns_que_nao_sao_identificadores(texto: str) -> None:
    # Arrange
    pseudonimizador = _pseudonimizador()

    # Act
    resultado = pseudonimizador.apply(texto)

    # Assert
    assert resultado == texto


def test_deveria_dar_o_mesmo_codigo_ao_mesmo_valor_e_numerar_os_diferentes() -> None:
    # Arrange
    pseudonimizador = _pseudonimizador()

    # Act
    resultado = pseudonimizador.apply(
        "CPF 123.456.789-09, outro 987.654.321-00, de novo 12345678909."
    )

    # Assert
    assert resultado == "CPF [CPF_1], outro [CPF_2], de novo [CPF_1]."


def test_deveria_manter_a_numeracao_entre_documentos_do_mesmo_laudo() -> None:
    # Arrange
    pseudonimizador = _pseudonimizador()
    pseudonimizador.apply("CPF 123.456.789-09")

    # Act
    segundo = pseudonimizador.apply("Outro 987.654.321-00 e o primeiro 123.456.789-09")

    # Assert
    assert segundo == "Outro [CPF_2] e o primeiro [CPF_1]"


def test_deveria_preferir_o_numero_de_identificacao_do_paciente_ao_cpf_generico() -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(Subject("Maria Exemplo", "123.456.789-09", None))

    # Act
    resultado = pseudonimizador.apply("Registro 123.456.789-09.")

    # Assert
    assert resultado == "Registro [IDENTIFICADOR_1]."
