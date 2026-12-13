"""Criptografia simétrica (Fernet) para segredos guardados em repouso."""

from cryptography.fernet import Fernet, InvalidToken


class DecryptionError(Exception):
    """Falha ao descriptografar: chave errada ou dado corrompido."""


def encrypt(plaintext: str, key: str) -> str:
    """Criptografa o texto com a chave Fernet. Retorna o texto cifrado (base64)."""
    return Fernet(key.encode()).encrypt(plaintext.encode()).decode()


def decrypt(ciphertext: str, key: str) -> str:
    """Descriptografa o texto cifrado; levanta DecryptionError se a chave não servir."""
    try:
        return Fernet(key.encode()).decrypt(ciphertext.encode()).decode()
    except InvalidToken as erro:
        raise DecryptionError("Não foi possível descriptografar") from erro


def encrypt_bytes(data: bytes, key: str) -> bytes:
    """Criptografa bytes com a chave Fernet. Retorna o token cifrado."""
    return Fernet(key.encode()).encrypt(data)


def decrypt_bytes(token: bytes, key: str) -> bytes:
    """Descriptografa o token; levanta DecryptionError se a chave não servir."""
    try:
        return Fernet(key.encode()).decrypt(token)
    except InvalidToken as erro:
        raise DecryptionError("Não foi possível descriptografar") from erro
