"""Segurança compartilhada: hash de senha, tokens JWT e tokens opacos."""

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from functools import lru_cache

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

PASSWORD_MIN_LENGTH = 12
JWT_ALGORITHM = "HS256"

_hasher = PasswordHasher()


class WeakPasswordError(ValueError):
    """Senha fora da política (tamanho mínimo)."""


class InvalidTokenError(Exception):
    """Token JWT ausente, expirado, adulterado ou de tipo inesperado."""


class TokenType(StrEnum):
    """Finalidade do token: sessão (access) ou etapa intermediária do login (challenge)."""

    ACCESS = "access"
    CHALLENGE = "challenge"


@dataclass(frozen=True)
class TokenClaims:
    """Conteúdo validado de um JWT."""

    subject: str
    token_type: TokenType
    token_id: str
    expires_at: datetime
    role: str | None = None
    scope: str | None = None


# region Senhas


def validate_password_policy(password: str) -> None:
    """Levanta WeakPasswordError se a senha tiver menos de 12 caracteres."""
    if len(password) < PASSWORD_MIN_LENGTH:
        raise WeakPasswordError(f"A senha deve ter ao menos {PASSWORD_MIN_LENGTH} caracteres")


def hash_password(password: str) -> str:
    """Retorna o hash argon2id (com salt aleatório) da senha."""
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Compara a senha com o hash; retorna False para senha errada ou hash inválido."""
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


@lru_cache
def _dummy_hash() -> str:
    return _hasher.hash("senha-ficticia-para-igualar-o-tempo-de-resposta")


def verify_dummy_password(password: str) -> None:
    """Gasta o mesmo tempo de uma verificação real, para não revelar e-mails inexistentes."""
    verify_password(_dummy_hash(), password)


# endregion

# region JWT


def issue_token(
    *,
    subject: str,
    token_type: TokenType,
    secret: str,
    ttl: timedelta,
    role: str | None = None,
    scope: str | None = None,
    now: datetime | None = None,
) -> str:
    """Emite um JWT HS256 assinado. `now` permite fixar o relógio nos testes."""
    emitido_em = now or datetime.now(UTC)
    payload: dict[str, object] = {
        "sub": subject,
        "typ": token_type.value,
        "jti": uuid.uuid4().hex,
        "iat": emitido_em,
        "exp": emitido_em + ttl,
    }
    if role is not None:
        payload["role"] = role
    if scope is not None:
        payload["scope"] = scope
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def decode_token(
    token: str, *, secret: str, expected_type: TokenType, now: datetime | None = None
) -> TokenClaims:
    """Valida assinatura, expiração e tipo; retorna as claims ou levanta InvalidTokenError.

    `now` permite fixar o relógio nos testes e na aplicação (expiração conferida aqui).
    """
    try:
        data = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],
            options={
                "require": ["exp", "iat", "sub", "typ", "jti"],
                "verify_exp": False,
                "verify_iat": False,
            },
        )
    except jwt.InvalidTokenError as erro:
        raise InvalidTokenError("Token inválido") from erro
    if int(data["exp"]) <= (now or datetime.now(UTC)).timestamp():
        raise InvalidTokenError("Token expirado")
    if data["typ"] != expected_type.value:
        raise InvalidTokenError("Tipo de token inesperado")
    return TokenClaims(
        subject=str(data["sub"]),
        token_type=expected_type,
        token_id=str(data["jti"]),
        expires_at=datetime.fromtimestamp(int(data["exp"]), tz=UTC),
        role=data.get("role"),
        scope=data.get("scope"),
    )


# endregion

# region Tokens opacos


def hash_token(raw_token: str) -> str:
    """Retorna o SHA-256 hexadecimal do token; só o hash é guardado no banco."""
    return hashlib.sha256(raw_token.encode()).hexdigest()


def generate_opaque_token() -> tuple[str, str]:
    """Gera um token aleatório de 256 bits. Retorna (token_bruto, hash_para_o_banco)."""
    bruto = secrets.token_urlsafe(32)
    return bruto, hash_token(bruto)


# endregion
