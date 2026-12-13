"""Login, sessão com refresh rotativo e bloqueio por tentativas."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.config import Settings
from app.modules.identity.models import User, UserStatus
from app.modules.identity.repositories.refresh_token_repository import RefreshTokenRepository
from app.modules.identity.repositories.user_repository import UserRepository
from app.modules.identity.schemas.auth import LoginStatus
from app.shared.security import (
    InvalidTokenError,
    TokenType,
    decode_token,
    generate_opaque_token,
    hash_token,
    issue_token,
    verify_dummy_password,
    verify_password,
)
from app.shared.security_log import log_security_event

SCOPE_BY_STATUS = {
    LoginStatus.PASSWORD_CHANGE_REQUIRED: "password_change",
    LoginStatus.MFA_ENROLLMENT_REQUIRED: "mfa_enrollment",
    LoginStatus.MFA_REQUIRED: "mfa_verification",
}


class InvalidCredentialsError(Exception):
    """E-mail/senha inválidos, conta suspensa ou bloqueada. Sempre a mesma resposta ao cliente."""


class InvalidSessionError(Exception):
    """Token de sessão ausente, expirado, revogado ou de conta suspensa."""


@dataclass(frozen=True)
class LoginChallenge:
    """Etapa pendente do login e o token temporário que a autoriza."""

    status: LoginStatus
    token: str


@dataclass(frozen=True)
class IssuedSession:
    """Par de tokens de uma sessão recém-aberta."""

    access_token: str
    refresh_token: str
    expires_in: int


class SessionService:
    """Regras de autenticação e de ciclo de vida da sessão."""

    def __init__(
        self,
        session: Session,
        settings: Settings,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._session = session
        self._settings = settings
        self._now = now
        self._users = UserRepository(session)
        self._refresh_tokens = RefreshTokenRepository(session)

    # region Login

    def authenticate(self, email: str, password: str) -> LoginChallenge:
        """Valida a senha e informa a próxima etapa do login, sem emitir tokens de sessão.

        Levanta InvalidCredentialsError para qualquer falha, sem distinguir o motivo.
        """
        user = self._users.get_by_email(email)
        now = self._now()
        if user is None:
            verify_dummy_password(password)
            log_security_event("login_failed", result="unknown_account")
            raise InvalidCredentialsError
        if user.locked_until is not None and user.locked_until > now:
            verify_dummy_password(password)
            log_security_event("login_failed", result="locked", user_id=user.id)
            raise InvalidCredentialsError
        if not verify_password(user.password_hash, password):
            self.register_failed_attempt(user)
            log_security_event("login_failed", result="bad_password", user_id=user.id)
            raise InvalidCredentialsError
        if user.status != UserStatus.ACTIVE.value:
            log_security_event("login_failed", result="suspended", user_id=user.id)
            raise InvalidCredentialsError
        self.reset_failed_attempts(user)
        log_security_event("login_password_ok", result="ok", user_id=user.id)
        return self.challenge_for(user)

    def challenge_for(self, user: User) -> LoginChallenge:
        """Define a próxima etapa (senha, cadastro do 2FA ou verificação) e emite o desafio."""
        if user.must_change_password:
            status = LoginStatus.PASSWORD_CHANGE_REQUIRED
        elif not user.totp_enabled:
            status = LoginStatus.MFA_ENROLLMENT_REQUIRED
        else:
            status = LoginStatus.MFA_REQUIRED
        token = issue_token(
            subject=str(user.id),
            token_type=TokenType.CHALLENGE,
            secret=self._settings.jwt_secret,
            ttl=timedelta(minutes=self._settings.challenge_token_minutes),
            scope=SCOPE_BY_STATUS[status],
            now=self._now(),
        )
        return LoginChallenge(status=status, token=token)

    # endregion

    # region Bloqueio

    def register_failed_attempt(self, user: User) -> None:
        """Conta uma falha e bloqueia a conta ao atingir o limite configurado."""
        user.failed_attempts += 1
        if user.failed_attempts >= self._settings.max_failed_attempts:
            user.locked_until = self._now() + timedelta(minutes=self._settings.lockout_minutes)
            user.failed_attempts = 0
            log_security_event("account_locked", result="locked", user_id=user.id)
        self._session.commit()

    def reset_failed_attempts(self, user: User) -> None:
        """Zera o contador e o bloqueio após um sucesso."""
        user.failed_attempts = 0
        user.locked_until = None
        self._session.commit()

    # endregion

    # region Sessão

    def issue_session(self, user: User, family_id: uuid.UUID | None = None) -> IssuedSession:
        """Abre uma sessão (nova família de refresh) para o usuário. Retorna os tokens."""
        raw, token_hash = generate_opaque_token()
        expires_at = self._now() + timedelta(days=self._settings.refresh_token_days)
        self._refresh_tokens.add(user.id, family_id or uuid.uuid4(), token_hash, expires_at)
        issued = self._build_session(user, raw)
        self._session.commit()
        return issued

    def refresh(self, raw_token: str) -> IssuedSession:
        """Troca o refresh token por um novo par (rotação).

        Token já trocado indica roubo: a família inteira é revogada. Levanta InvalidSessionError.
        """
        now = self._now()
        token = self._refresh_tokens.get_by_hash(hash_token(raw_token))
        if token is None:
            raise InvalidSessionError
        if token.revoked_at is not None:
            if token.replaced_by is not None:
                self._refresh_tokens.revoke_family(token.family_id, now)
                self._session.commit()
                log_security_event(
                    "refresh_reuse_detected", result="family_revoked", user_id=token.user_id
                )
            raise InvalidSessionError
        user = self._users.get_by_id(token.user_id)
        if token.expires_at <= now or user is None or user.status != UserStatus.ACTIVE.value:
            raise InvalidSessionError
        raw, token_hash = generate_opaque_token()
        expires_at = now + timedelta(days=self._settings.refresh_token_days)
        novo = self._refresh_tokens.add(user.id, token.family_id, token_hash, expires_at)
        self._refresh_tokens.mark_replaced(token, novo.id, now)
        issued = self._build_session(user, raw)
        self._session.commit()
        log_security_event("refresh_ok", result="ok", user_id=user.id)
        return issued

    def logout(self, raw_token: str) -> None:
        """Revoga a sessão do refresh token informado. Silencioso se o token for desconhecido."""
        token = self._refresh_tokens.get_by_hash(hash_token(raw_token))
        if token is not None:
            self._refresh_tokens.revoke_family(token.family_id, self._now())
            self._session.commit()
            log_security_event("logout", result="ok", user_id=token.user_id)

    def authenticate_access_token(self, access_token: str) -> User:
        """Valida o access token e o estado atual da conta. Levanta InvalidSessionError."""
        try:
            claims = decode_token(
                access_token,
                secret=self._settings.jwt_secret,
                expected_type=TokenType.ACCESS,
                now=self._now(),
            )
            user = self._users.get_by_id(uuid.UUID(claims.subject))
        except (InvalidTokenError, ValueError):
            raise InvalidSessionError from None
        if user is None or user.status != UserStatus.ACTIVE.value:
            raise InvalidSessionError
        return user

    def _build_session(self, user: User, raw_refresh_token: str) -> IssuedSession:
        ttl = timedelta(minutes=self._settings.access_token_minutes)
        access = issue_token(
            subject=str(user.id),
            token_type=TokenType.ACCESS,
            secret=self._settings.jwt_secret,
            ttl=ttl,
            role=user.role,
            now=self._now(),
        )
        return IssuedSession(access, raw_refresh_token, int(ttl.total_seconds()))

    # endregion
