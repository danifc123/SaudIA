"""Contratos HTTP de autenticação."""

from enum import StrEnum

from pydantic import BaseModel


class LoginStatus(StrEnum):
    """Próxima etapa exigida após a senha correta."""

    PASSWORD_CHANGE_REQUIRED = "password_change_required"
    MFA_ENROLLMENT_REQUIRED = "mfa_enrollment_required"
    MFA_REQUIRED = "mfa_required"


class LoginRequest(BaseModel):
    """Credenciais enviadas no login."""

    email: str
    password: str


class LoginResponse(BaseModel):
    """Etapa pendente e token temporário para concluí-la. Nenhum token de sessão sai aqui."""

    status: LoginStatus
    challenge_token: str


class TokenResponse(BaseModel):
    """Access token de sessão; o refresh token vai somente em cookie."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int


class PasswordChangeRequest(BaseModel):
    """Troca obrigatória de senha, autorizada pelo token temporário."""

    challenge_token: str
    new_password: str


class ChallengeRequest(BaseModel):
    """Requisição que só apresenta o token temporário."""

    challenge_token: str


class CodeRequest(BaseModel):
    """Token temporário e código informado (TOTP ou de recuperação)."""

    challenge_token: str
    code: str


class EnrollmentResponse(BaseModel):
    """Segredo TOTP e URI para gerar o QR code. Exibidos apenas no cadastro."""

    secret: str
    otpauth_uri: str


class EnrollmentConfirmedResponse(TokenResponse):
    """Sessão aberta e códigos de recuperação, exibidos uma única vez."""

    recovery_codes: list[str]
