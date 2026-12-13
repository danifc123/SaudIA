"""Troca obrigatória de senha, cadastro e verificação do 2FA (TOTP) e códigos de recuperação."""

import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

import pyotp
from pyotp.exceptions import OTPVerificationError
from sqlalchemy.orm import Session

from app.config import Settings
from app.modules.identity.models import User, UserStatus
from app.modules.identity.repositories.recovery_code_repository import RecoveryCodeRepository
from app.modules.identity.repositories.refresh_token_repository import RefreshTokenRepository
from app.modules.identity.repositories.user_repository import UserRepository
from app.modules.identity.services.session_service import (
    IssuedSession,
    LoginChallenge,
    SessionService,
)
from app.shared.crypto import decrypt, encrypt
from app.shared.security import (
    InvalidTokenError,
    TokenType,
    WeakPasswordError,
    decode_token,
    hash_password,
    hash_token,
    validate_password_policy,
    verify_password,
)
from app.shared.security_log import log_security_event

ISSUER = "SaudIA"
RECOVERY_CODE_COUNT = 8
TOTP_CODE_LENGTH = 6
TOTP_TOLERANCE_STEPS = 1


class InvalidChallengeError(Exception):
    """Token temporário inválido, expirado, de outra etapa, ou código incorreto."""


@dataclass(frozen=True)
class Enrollment:
    """Dados para configurar o aplicativo autenticador."""

    secret: str
    otpauth_uri: str


class TwoFactorService:
    """Etapas do login posteriores à senha."""

    def __init__(
        self,
        session: Session,
        settings: Settings,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._session = session
        self._settings = settings
        self._now = now
        self._sessions = SessionService(session, settings, now)
        self._users = UserRepository(session)
        self._recovery_codes = RecoveryCodeRepository(session)
        self._refresh_tokens = RefreshTokenRepository(session)

    # region Troca de senha

    def change_required_password(self, challenge_token: str, new_password: str) -> LoginChallenge:
        """Troca a senha provisória e devolve a próxima etapa. Levanta WeakPasswordError."""
        user = self._user_from_challenge(challenge_token, "password_change")
        validate_password_policy(new_password)
        if verify_password(user.password_hash, new_password):
            raise WeakPasswordError("A nova senha deve ser diferente da atual")
        user.password_hash = hash_password(new_password)
        user.must_change_password = False
        self._refresh_tokens.revoke_all_for_user(user.id, self._now())
        self._session.commit()
        log_security_event("password_changed", result="ok", user_id=user.id)
        return self._sessions.challenge_for(user)

    # endregion

    # region Cadastro

    def start_enrollment(self, challenge_token: str) -> Enrollment:
        """Gera um segredo TOTP (guardado criptografado, ainda inativo). Retorna segredo e URI."""
        user = self._user_from_challenge(challenge_token, "mfa_enrollment")
        secret = pyotp.random_base32()
        user.totp_secret_encrypted = encrypt(secret, self._settings.encryption_key)
        user.totp_last_timecode = None
        self._session.commit()
        uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name=ISSUER)
        return Enrollment(secret=secret, otpauth_uri=uri)

    def confirm_enrollment(
        self, challenge_token: str, code: str
    ) -> tuple[IssuedSession, list[str]]:
        """Ativa o 2FA com um código válido e abre a sessão.

        Retorna a sessão e os códigos de recuperação (exibidos uma única vez).
        """
        user = self._user_from_challenge(challenge_token, "mfa_enrollment")
        if user.totp_secret_encrypted is None or not self._accept_totp(user, code):
            self._sessions.register_failed_attempt(user)
            log_security_event("2fa_enrollment_failed", result="bad_code", user_id=user.id)
            raise InvalidChallengeError
        user.totp_enabled = True
        codes = [self._new_recovery_code() for _ in range(RECOVERY_CODE_COUNT)]
        self._recovery_codes.replace_all(user.id, [hash_token(_normalize(c)) for c in codes])
        self._sessions.reset_failed_attempts(user)
        log_security_event("2fa_enrolled", result="ok", user_id=user.id)
        return self._sessions.issue_session(user), codes

    # endregion

    # region Verificação

    def verify_login(self, challenge_token: str, code: str) -> IssuedSession:
        """Conclui o login com código TOTP ou de recuperação. Levanta InvalidChallengeError."""
        user = self._user_from_challenge(challenge_token, "mfa_verification")
        if not user.totp_enabled or not self._accept_second_factor(user, code):
            self._sessions.register_failed_attempt(user)
            log_security_event("2fa_failed", result="bad_code", user_id=user.id)
            raise InvalidChallengeError
        self._sessions.reset_failed_attempts(user)
        log_security_event("2fa_ok", result="ok", user_id=user.id)
        return self._sessions.issue_session(user, uuid.uuid4())

    # endregion

    # region Auxiliares

    def _accept_second_factor(self, user: User, code: str) -> bool:
        if _is_totp_format(code):
            return self._accept_totp(user, code)
        return self._recovery_codes.consume(user.id, hash_token(_normalize(code)), self._now())

    def _accept_totp(self, user: User, code: str) -> bool:
        """Valida o TOTP na janela de tolerância e recusa passo de tempo já utilizado."""
        if user.totp_secret_encrypted is None or not _is_totp_format(code):
            return False
        secret = decrypt(user.totp_secret_encrypted, self._settings.encryption_key)
        try:
            timecode = pyotp.TOTP(secret).verify_and_get_timecode(
                code, for_time=self._now(), valid_window=TOTP_TOLERANCE_STEPS
            )
        except OTPVerificationError:
            return False
        if user.totp_last_timecode is not None and timecode <= user.totp_last_timecode:
            return False
        user.totp_last_timecode = timecode
        return True

    def _user_from_challenge(self, token: str, scope: str) -> User:
        """Valida o token temporário e o estado da conta para a etapa. Retorna o usuário."""
        try:
            claims = decode_token(
                token,
                secret=self._settings.jwt_secret,
                expected_type=TokenType.CHALLENGE,
                now=self._now(),
            )
            user = self._users.get_by_id(uuid.UUID(claims.subject))
        except (InvalidTokenError, ValueError):
            raise InvalidChallengeError from None
        if claims.scope != scope or user is None:
            raise InvalidChallengeError
        locked = user.locked_until is not None and user.locked_until > self._now()
        if locked or user.status != UserStatus.ACTIVE.value:
            raise InvalidChallengeError
        if not self._state_allows(user, scope):
            raise InvalidChallengeError
        return user

    @staticmethod
    def _state_allows(user: User, scope: str) -> bool:
        if scope == "password_change":
            return user.must_change_password
        if user.must_change_password:
            return False
        if scope == "mfa_enrollment":
            return not user.totp_enabled
        return user.totp_enabled

    @staticmethod
    def _new_recovery_code() -> str:
        bruto = secrets.token_hex(8)
        return "-".join(bruto[i : i + 4] for i in range(0, 16, 4))

    # endregion


def _is_totp_format(code: str) -> bool:
    return len(code) == TOTP_CODE_LENGTH and code.isdigit()


def _normalize(code: str) -> str:
    """Padroniza o código de recuperação (sem traços, espaços ou maiúsculas)."""
    return code.replace("-", "").replace(" ", "").lower()
