import logging
from datetime import date

import pytest

from app.shared.pseudonymization import Pseudonymizer, Subject

NOME = "Maria Exemplo Silva"
CPF = "123.456.789-09"


def test_deveria_nao_gravar_log_com_nome_cpf_ou_texto_ao_pseudonimizar_e_restaurar(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(Subject(NOME, "0123", date(2015, 3, 9)))
    texto = f"{NOME}, CPF {CPF}, relato clínico fictício."

    # Act
    with caplog.at_level(logging.DEBUG):
        enviado = pseudonimizador.apply(texto)
        pseudonimizador.leaked(enviado)
        pseudonimizador.restore(enviado)

    # Assert
    assert caplog.records == []


def test_deveria_nao_gravar_log_quando_ha_vazamento_detectado(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    pseudonimizador = Pseudonymizer(Subject(NOME))

    # Act
    with caplog.at_level(logging.DEBUG):
        vazou = pseudonimizador.leaked(f"Relato de {NOME} com CPF {CPF}.")

    # Assert
    assert vazou is True
    assert caplog.records == []
