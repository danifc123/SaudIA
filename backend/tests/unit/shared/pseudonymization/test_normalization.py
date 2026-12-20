import pytest

from app.shared.pseudonymization.normalization import normalize


def test_deveria_normalizar_sem_acento_sem_diferenciar_caixa_e_com_espacos_colapsados() -> None:
    # Arrange
    original = "MARÍA   da\tSilva\n Exemplo"

    # Act
    normalizado = normalize(original)

    # Assert
    assert normalizado.text == "maria da silva exemplo"


def test_deveria_tratar_acento_decomposto_como_o_acento_composto() -> None:
    # Arrange
    composto = "Mar\u00eda"
    decomposto = "Mari\u0301a"

    # Act
    a, b = normalize(composto), normalize(decomposto)

    # Assert
    assert a.text == b.text == "maria"


def test_deveria_devolver_um_trecho_de_cada_caractere_normalizado() -> None:
    # Arrange
    original = "Olá   MARÍA  Exemplo"

    # Act
    normalizado = normalize(original)

    # Assert
    assert len(normalizado.spans) == len(normalizado.text)


def test_deveria_mapear_um_trecho_normalizado_de_volta_ao_trecho_original() -> None:
    # Arrange
    original = "Olá   MARÍA  Exemplo, filha"
    normalizado = normalize(original)
    inicio = normalizado.text.index("maria exemplo")
    fim = inicio + len("maria exemplo")

    # Act
    trecho = normalizado.original_slice(inicio, fim)

    # Assert
    assert trecho == "MARÍA  Exemplo"


def test_deveria_incluir_o_acento_decomposto_no_fim_do_trecho_original() -> None:
    # Arrange
    original = "Paciente Jose\u0301."
    normalizado = normalize(original)
    inicio = normalizado.text.index("jose")

    # Act
    trecho = normalizado.original_slice(inicio, inicio + len("jose"))

    # Assert
    assert trecho == "Jose\u0301"


def test_deveria_trocar_so_os_trechos_pedidos_e_preservar_o_resto_do_texto() -> None:
    # Arrange
    original = "Olá   MARÍA  Exemplo, filha de Ana.\nFim"
    normalizado = normalize(original)
    inicio = normalizado.text.index("maria exemplo")
    fim = inicio + len("maria exemplo")

    # Act
    resultado = normalizado.substitute([(inicio, fim, "[PACIENTE_1]")])

    # Assert
    assert resultado == "Olá   [PACIENTE_1], filha de Ana.\nFim"


def test_deveria_ignorar_troca_que_se_sobrepoe_a_outra_ja_aplicada() -> None:
    # Arrange
    normalizado = normalize("abcdef")

    # Act
    resultado = normalizado.substitute([(0, 4, "[X]"), (2, 6, "[Y]")])

    # Assert
    assert resultado == "[X]ef"


@pytest.mark.parametrize("texto", ["", "   ", "\n\t"])
def test_deveria_aceitar_texto_vazio_ou_so_com_espacos(texto: str) -> None:
    # Arrange e Act
    normalizado = normalize(texto)

    # Assert
    assert normalizado.substitute([]) == texto
