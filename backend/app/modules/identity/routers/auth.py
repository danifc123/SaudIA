"""Rotas REST de autenticação: /api/v1/auth."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status

from app.config import Settings
from app.dependencies import get_settings
from app.modules.identity.routers.cookies import (
    REFRESH_COOKIE_NAME,
    REFRESH_COOKIE_PATH,
    attach_refresh_cookie,
)
from app.modules.identity.schemas.auth import (
    ChallengeRequest,
    CodeRequest,
    EnrollmentConfirmedResponse,
    EnrollmentResponse,
    LoginRequest,
    LoginResponse,
    PasswordChangeRequest,
    TokenResponse,
)
from app.modules.identity.services.authorization import (
    get_session_service,
    get_two_factor_service,
)
from app.modules.identity.services.session_service import (
    InvalidCredentialsError,
    InvalidSessionError,
    SessionService,
)
from app.modules.identity.services.two_factor_service import (
    InvalidChallengeError,
    TwoFactorService,
)
from app.shared.security import WeakPasswordError

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

ServiceDep = Annotated[SessionService, Depends(get_session_service)]
TwoFactorDep = Annotated[TwoFactorService, Depends(get_two_factor_service)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE_NAME)]


@router.post("/login")
def login(body: LoginRequest, service: ServiceDep) -> LoginResponse:
    """Valida as credenciais e devolve a próxima etapa; tokens de sessão só após o 2FA."""
    try:
        challenge = service.authenticate(body.email, body.password)
    except InvalidCredentialsError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciais inválidas") from None
    return LoginResponse(status=challenge.status, challenge_token=challenge.token)


@router.post("/refresh")
def refresh(
    response: Response, service: ServiceDep, settings: SettingsDep, token: RefreshCookie = None
) -> TokenResponse:
    """Troca o refresh token (cookie) por um novo par e regrava o cookie."""
    if token is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sessão inválida")
    try:
        issued = service.refresh(token)
    except InvalidSessionError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sessão inválida") from None
    attach_refresh_cookie(response, issued.refresh_token, settings)
    return TokenResponse(access_token=issued.access_token, expires_in=issued.expires_in)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, service: ServiceDep, token: RefreshCookie = None) -> None:
    """Revoga a sessão e apaga o cookie."""
    if token is not None:
        service.logout(token)
    response.delete_cookie(REFRESH_COOKIE_NAME, path=REFRESH_COOKIE_PATH)


def _invalid_challenge() -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciais inválidas")


@router.post("/password/change-required")
def change_required_password(body: PasswordChangeRequest, service: TwoFactorDep) -> LoginResponse:
    """Troca a senha provisória e devolve a próxima etapa, sem tokens de sessão."""
    try:
        challenge = service.change_required_password(body.challenge_token, body.new_password)
    except InvalidChallengeError:
        raise _invalid_challenge() from None
    except WeakPasswordError as erro:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(erro)) from None
    return LoginResponse(status=challenge.status, challenge_token=challenge.token)


@router.post("/2fa/enroll")
def enroll_two_factor(body: ChallengeRequest, service: TwoFactorDep) -> EnrollmentResponse:
    """Inicia o cadastro do 2FA e devolve o segredo e a URI do QR code."""
    try:
        enrollment = service.start_enrollment(body.challenge_token)
    except InvalidChallengeError:
        raise _invalid_challenge() from None
    return EnrollmentResponse(secret=enrollment.secret, otpauth_uri=enrollment.otpauth_uri)


@router.post("/2fa/confirm")
def confirm_two_factor(
    body: CodeRequest, response: Response, service: TwoFactorDep, settings: SettingsDep
) -> EnrollmentConfirmedResponse:
    """Ativa o 2FA com um código válido, abre a sessão e exibe os códigos de recuperação."""
    try:
        issued, codes = service.confirm_enrollment(body.challenge_token, body.code)
    except InvalidChallengeError:
        raise _invalid_challenge() from None
    attach_refresh_cookie(response, issued.refresh_token, settings)
    return EnrollmentConfirmedResponse(
        access_token=issued.access_token, expires_in=issued.expires_in, recovery_codes=codes
    )


@router.post("/login/2fa")
def login_two_factor(
    body: CodeRequest, response: Response, service: TwoFactorDep, settings: SettingsDep
) -> TokenResponse:
    """Conclui o login com código TOTP ou de recuperação e emite os tokens."""
    try:
        issued = service.verify_login(body.challenge_token, body.code)
    except InvalidChallengeError:
        raise _invalid_challenge() from None
    attach_refresh_cookie(response, issued.refresh_token, settings)
    return TokenResponse(access_token=issued.access_token, expires_in=issued.expires_in)
