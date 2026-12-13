from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.shared.security import (
    InvalidTokenError,
    TokenType,
    WeakPasswordError,
    decode_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    issue_token,
    validate_password_policy,
    verify_password,
)

SEGREDO = "segredo-jwt-ficticio-para-testes-com-mais-de-32-caracteres"
SENHA_FICTICIA = "senha-ficticia-segura-123"


def test_deveria_aceitar_a_senha_correta_e_recusar_a_errada_quando_verificar_hash() -> None:
    # Arrange
    hash_da_senha = hash_password(SENHA_FICTICIA)

    # Act
    correta = verify_password(hash_da_senha, SENHA_FICTICIA)
    errada = verify_password(hash_da_senha, "outra-senha-ficticia-456")

    # Assert
    assert correta is True
    assert errada is False


def test_deveria_gerar_hash_que_nao_contem_a_senha_e_usa_salt_diferente_a_cada_chamada() -> None:
    # Arrange e Act
    primeiro = hash_password(SENHA_FICTICIA)
    segundo = hash_password(SENHA_FICTICIA)

    # Assert
    assert SENHA_FICTICIA not in primeiro
    assert primeiro != segundo


def test_deveria_recusar_hash_invalido_sem_levantar_excecao() -> None:
    # Arrange e Act
    resultado = verify_password("isto-nao-e-um-hash", SENHA_FICTICIA)

    # Assert
    assert resultado is False


def test_deveria_recusar_senha_com_menos_de_12_caracteres() -> None:
    # Arrange
    senha_curta = "curta-123"

    # Act e Assert
    with pytest.raises(WeakPasswordError):
        validate_password_policy(senha_curta)


def test_deveria_aceitar_senha_com_12_caracteres_ou_mais() -> None:
    # Arrange e Act e Assert
    validate_password_policy("exatos-12-ch")


def test_deveria_validar_access_token_valido() -> None:
    # Arrange
    token = issue_token(
        subject="usuario-1",
        token_type=TokenType.ACCESS,
        secret=SEGREDO,
        ttl=timedelta(minutes=15),
        role="profissional",
    )

    # Act
    claims = decode_token(token, secret=SEGREDO, expected_type=TokenType.ACCESS)

    # Assert
    assert claims.subject == "usuario-1"
    assert claims.role == "profissional"
    assert claims.token_type is TokenType.ACCESS


def test_deveria_recusar_token_expirado() -> None:
    # Arrange
    token = issue_token(
        subject="usuario-1",
        token_type=TokenType.ACCESS,
        secret=SEGREDO,
        ttl=timedelta(minutes=15),
        now=datetime.now(UTC) - timedelta(hours=1),
    )

    # Act e Assert
    with pytest.raises(InvalidTokenError):
        decode_token(token, secret=SEGREDO, expected_type=TokenType.ACCESS)


def test_deveria_recusar_token_adulterado() -> None:
    # Arrange
    token = issue_token(
        subject="usuario-1", token_type=TokenType.ACCESS, secret=SEGREDO, ttl=timedelta(minutes=15)
    )
    adulterado = token[:-3] + ("AAA" if not token.endswith("AAA") else "BBB")

    # Act e Assert
    with pytest.raises(InvalidTokenError):
        decode_token(adulterado, secret=SEGREDO, expected_type=TokenType.ACCESS)


def test_deveria_recusar_token_assinado_com_outro_segredo() -> None:
    # Arrange
    token = issue_token(
        subject="usuario-1",
        token_type=TokenType.ACCESS,
        secret="outro-segredo-ficticio-" * 3,
        ttl=timedelta(minutes=15),
    )

    # Act e Assert
    with pytest.raises(InvalidTokenError):
        decode_token(token, secret=SEGREDO, expected_type=TokenType.ACCESS)


def test_deveria_recusar_token_de_outro_tipo() -> None:
    # Arrange
    desafio = issue_token(
        subject="usuario-1",
        token_type=TokenType.CHALLENGE,
        secret=SEGREDO,
        ttl=timedelta(minutes=5),
        scope="mfa_verification",
    )

    # Act e Assert
    with pytest.raises(InvalidTokenError):
        decode_token(desafio, secret=SEGREDO, expected_type=TokenType.ACCESS)


def test_deveria_recusar_token_sem_assinatura() -> None:
    # Arrange
    sem_assinatura = jwt.encode(
        {"sub": "usuario-1", "typ": "access", "exp": datetime.now(UTC) + timedelta(minutes=5)},
        key="",
        algorithm="none",
    )

    # Act e Assert
    with pytest.raises(InvalidTokenError):
        decode_token(sem_assinatura, secret=SEGREDO, expected_type=TokenType.ACCESS)


def test_deveria_guardar_o_escopo_no_token_de_desafio() -> None:
    # Arrange
    token = issue_token(
        subject="usuario-1",
        token_type=TokenType.CHALLENGE,
        secret=SEGREDO,
        ttl=timedelta(minutes=5),
        scope="mfa_enrollment",
    )

    # Act
    claims = decode_token(token, secret=SEGREDO, expected_type=TokenType.CHALLENGE)

    # Assert
    assert claims.scope == "mfa_enrollment"


def test_deveria_gerar_token_opaco_unico_e_guardar_apenas_o_hash() -> None:
    # Arrange e Act
    bruto_1, hash_1 = generate_opaque_token()
    bruto_2, _ = generate_opaque_token()

    # Assert
    assert bruto_1 != bruto_2
    assert hash_1 == hash_token(bruto_1)
    assert bruto_1 not in hash_1
    assert len(hash_1) == 64
