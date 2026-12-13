import pytest
from cryptography.fernet import Fernet

from app.shared.crypto import DecryptionError, decrypt, encrypt

CHAVE_A = "change-me-dev-only-key000000000000000000000="
CHAVE_B = Fernet.generate_key().decode()  # chave aleatória válida, diferente da A


def test_deveria_recuperar_o_texto_original_quando_descriptografar_com_a_mesma_chave() -> None:
    # Arrange
    segredo = "JBSWY3DPEHPK3PXP"

    # Act
    cifrado = encrypt(segredo, CHAVE_A)

    # Assert
    assert segredo not in cifrado
    assert decrypt(cifrado, CHAVE_A) == segredo


def test_deveria_falhar_ao_descriptografar_com_chave_diferente() -> None:
    # Arrange
    cifrado = encrypt("JBSWY3DPEHPK3PXP", CHAVE_A)

    # Act e Assert
    with pytest.raises(DecryptionError):
        decrypt(cifrado, CHAVE_B)
