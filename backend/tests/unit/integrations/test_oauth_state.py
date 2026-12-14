import uuid
from datetime import timedelta

import jwt
import pytest

from app.modules.integrations.services.oauth_state import (
    STATE_MINUTES,
    InvalidOAuthStateError,
    issue_state,
    read_state,
)
from tests.support.clock import RelogioFalso

SEGREDO = "segredo-jwt-ficticio-apenas-para-testes"


def test_deveria_ler_de_volta_o_dono_e_o_nonce_do_estado_assinado() -> None:
    # Arrange
    relogio, dono = RelogioFalso(), uuid.uuid4()
    estado = issue_state(dono, "nonce-ficticio", SEGREDO, relogio())

    # Act
    lido = read_state(estado, SEGREDO, relogio())

    # Assert
    assert (lido.owner_id, lido.nonce) == (dono, "nonce-ficticio")


def test_deveria_recusar_estado_expirado_adulterado_ou_de_outro_proposito() -> None:
    # Arrange
    relogio, dono = RelogioFalso(), uuid.uuid4()
    estado = issue_state(dono, "n", SEGREDO, relogio())
    adulterado = estado[:-2] + ("aa" if not estado.endswith("aa") else "bb")
    outro_proposito = jwt.encode(
        {"sub": str(dono), "purpose": "login", "jti": "n", "exp": relogio().timestamp() + 60},
        SEGREDO,
        algorithm="HS256",
    )
    assinado_por_outro = issue_state(dono, "n", "outro-segredo-ficticio-0000000000000", relogio())
    relogio.avancar(minutes=STATE_MINUTES + 1)

    # Act e Assert
    for invalido in (estado, adulterado, outro_proposito, assinado_por_outro, "lixo"):
        with pytest.raises(InvalidOAuthStateError):
            read_state(invalido, SEGREDO, relogio())


def test_deveria_aceitar_o_estado_ate_o_limite_de_validade() -> None:
    # Arrange
    relogio, dono = RelogioFalso(), uuid.uuid4()
    estado = issue_state(dono, "n", SEGREDO, relogio())
    relogio.avancar(minutes=STATE_MINUTES - 1)

    # Act
    lido = read_state(estado, SEGREDO, relogio())

    # Assert
    assert lido.owner_id == dono
    assert timedelta(minutes=STATE_MINUTES) > timedelta(minutes=9)
