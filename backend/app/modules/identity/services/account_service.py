"""Gestão de contas: criação, suspensão, redefinições e troca da própria senha."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.modules.identity.models import Role, User, UserStatus
from app.modules.identity.repositories.recovery_code_repository import RecoveryCodeRepository
from app.modules.identity.repositories.refresh_token_repository import RefreshTokenRepository
from app.modules.identity.repositories.user_repository import UserRepository
from app.shared.security import (
    WeakPasswordError,
    hash_password,
    hash_token,
    validate_password_policy,
    verify_password,
)
from app.shared.security_log import log_security_event


class UserNotFoundError(Exception):
    """Conta inexistente."""


class SelfSuspensionError(Exception):
    """O admin tentou suspender a própria conta."""


class AdminTargetError(Exception):
    """Operação não permitida pela API sobre uma conta admin."""


class WrongCurrentPasswordError(Exception):
    """Senha atual informada está incorreta."""


class AccountService:
    """Regras de gestão de contas do módulo identity."""

    def __init__(
        self, session: Session, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._session = session
        self._now = now
        self._users = UserRepository(session)
        self._refresh_tokens = RefreshTokenRepository(session)
        self._recovery_codes = RecoveryCodeRepository(session)

    # region Criação e consulta

    def create_admin(self, email: str, name: str, password: str) -> User:
        """Cria um admin ativo. Levanta WeakPasswordError ou DuplicateEmailError."""
        validate_password_policy(password)
        user = self._users.add(
            email=email, name=name, password_hash=hash_password(password), role=Role.ADMIN
        )
        self._session.commit()
        return user

    def create_professional(self, email: str, name: str, temporary_password: str) -> User:
        """Cria um profissional marcado para trocar a senha e cadastrar o 2FA no primeiro login."""
        validate_password_policy(temporary_password)
        user = self._users.add(
            email=email,
            name=name,
            password_hash=hash_password(temporary_password),
            role=Role.PROFISSIONAL,
        )
        user.must_change_password = True
        self._session.commit()
        log_security_event("user_created", result="ok", user_id=user.id)
        return user

    def list_users(self) -> list[User]:
        """Lista as contas (somente dados cadastrais)."""
        return self._users.list_all()

    def get_user(self, user_id: uuid.UUID) -> User:
        """Busca uma conta. Levanta UserNotFoundError."""
        user = self._users.get_by_id(user_id)
        if user is None:
            raise UserNotFoundError
        return user

    # endregion

    # region Status

    def suspend(self, actor: User, user_id: uuid.UUID) -> User:
        """Suspende a conta e revoga suas sessões. Levanta SelfSuspensionError."""
        user = self.get_user(user_id)
        if user.id == actor.id:
            raise SelfSuspensionError
        user.status = UserStatus.SUSPENDED.value
        self._refresh_tokens.revoke_all_for_user(user.id, self._now())
        self._session.commit()
        log_security_event("user_suspended", result="ok", user_id=user.id)
        return user

    def reactivate(self, user_id: uuid.UUID) -> User:
        """Reativa a conta suspensa e limpa o bloqueio por tentativas."""
        user = self.get_user(user_id)
        user.status = UserStatus.ACTIVE.value
        user.failed_attempts = 0
        user.locked_until = None
        self._session.commit()
        log_security_event("user_reactivated", result="ok", user_id=user.id)
        return user

    # endregion

    # region Redefinições

    def reset_password(self, user_id: uuid.UUID, temporary_password: str) -> User:
        """Define senha temporária, revoga sessões e exige a troca no próximo login."""
        validate_password_policy(temporary_password)
        user = self.get_user(user_id)
        user.password_hash = hash_password(temporary_password)
        user.must_change_password = True
        self._refresh_tokens.revoke_all_for_user(user.id, self._now())
        self._session.commit()
        log_security_event("password_reset", result="ok", user_id=user.id)
        return user

    def reset_two_factor(self, user_id: uuid.UUID) -> User:
        """Redefine o 2FA de um profissional (o de admin só pela CLI). Levanta AdminTargetError."""
        user = self.get_user(user_id)
        if user.role == Role.ADMIN.value:
            raise AdminTargetError
        return self._clear_two_factor(user)

    def reset_two_factor_by_email(self, email: str) -> User:
        """Redefine o 2FA de qualquer conta, usado pela CLI. Levanta UserNotFoundError."""
        user = self._users.get_by_email(email)
        if user is None:
            raise UserNotFoundError
        return self._clear_two_factor(user)

    def _clear_two_factor(self, user: User) -> User:
        user.totp_secret_encrypted = None
        user.totp_enabled = False
        user.totp_last_timecode = None
        self._recovery_codes.replace_all(user.id, [])
        self._refresh_tokens.revoke_all_for_user(user.id, self._now())
        self._session.commit()
        log_security_event("2fa_reset", result="ok", user_id=user.id)
        return user

    def change_own_password(
        self, user: User, current_password: str, new_password: str, keep_refresh_token: str | None
    ) -> None:
        """Troca a própria senha e revoga as outras sessões (preserva a do refresh informado).

        Levanta WrongCurrentPasswordError ou WeakPasswordError.
        """
        if not verify_password(user.password_hash, current_password):
            raise WrongCurrentPasswordError
        validate_password_policy(new_password)
        if verify_password(user.password_hash, new_password):
            raise WeakPasswordError("A nova senha deve ser diferente da atual")
        keep_family = None
        if keep_refresh_token is not None:
            atual = self._refresh_tokens.get_by_hash(hash_token(keep_refresh_token))
            if atual is not None and atual.user_id == user.id and atual.revoked_at is None:
                keep_family = atual.family_id
        user.password_hash = hash_password(new_password)
        self._refresh_tokens.revoke_all_for_user(user.id, self._now(), keep_family=keep_family)
        self._session.commit()
        log_security_event("own_password_changed", result="ok", user_id=user.id)

    # endregion
