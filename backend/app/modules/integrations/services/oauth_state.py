"""Estado assinado do fluxo OAuth: identifica o profissional no retorno do Google.

O navegador volta do Google sem cabeçalho de autorização; por isso o `state` leva o id do
profissional, um nonce de uso único e uma validade curta, assinados com o segredo da aplicação.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

import jwt

STATE_MINUTES = 10
PURPOSE = "drive_oauth"
ALGORITHM = "HS256"


class InvalidOAuthStateError(Exception):
    """Estado adulterado, expirado, de outro propósito ou já usado."""


@dataclass(frozen=True)
class OAuthState:
    """Conteúdo lido de um estado válido."""

    owner_id: uuid.UUID
    nonce: str


def issue_state(owner_id: uuid.UUID, nonce: str, secret: str, now: datetime) -> str:
    """Assina o estado com validade de `STATE_MINUTES`. Retorna o texto para a URL do Google."""
    claims = {
        "sub": str(owner_id),
        "purpose": PURPOSE,
        "jti": nonce,
        "exp": (now + timedelta(minutes=STATE_MINUTES)).timestamp(),
    }
    return jwt.encode(claims, secret, algorithm=ALGORITHM)


def read_state(state: str, secret: str, now: datetime) -> OAuthState:
    """Valida assinatura, propósito e validade (pelo relógio da aplicação) e devolve o conteúdo.

    Levanta InvalidOAuthStateError em qualquer falha, sem dizer qual.
    """
    try:
        claims = jwt.decode(state, secret, algorithms=[ALGORITHM], options={"verify_exp": False})
        if claims["purpose"] != PURPOSE or float(claims["exp"]) <= now.timestamp():
            raise InvalidOAuthStateError
        return OAuthState(uuid.UUID(claims["sub"]), str(claims["jti"]))
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        raise InvalidOAuthStateError from None
