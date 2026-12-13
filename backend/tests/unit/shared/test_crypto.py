import pytest
from cryptography.fernet import Fernet

from app.shared.crypto import DecryptionError, decrypt, decrypt_bytes, encrypt, encrypt_bytes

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


def test_deveria_recuperar_os_bytes_originais_e_nao_deixar_o_conteudo_visivel_no_cifrado() -> None:
    # Arrange
    conteudo = b"%PDF-1.4 conteudo-ficticio-reconhecivel"

    # Act
    cifrado = encrypt_bytes(conteudo, CHAVE_A)

    # Assert
    assert b"conteudo-ficticio-reconhecivel" not in cifrado
    assert decrypt_bytes(cifrado, CHAVE_A) == conteudo


def test_deveria_falhar_ao_descriptografar_bytes_com_chave_diferente() -> None:
    # Arrange
    cifrado = encrypt_bytes(b"conteudo", CHAVE_A)

    # Act e Assert
    with pytest.raises(DecryptionError):
        decrypt_bytes(cifrado, CHAVE_B)
