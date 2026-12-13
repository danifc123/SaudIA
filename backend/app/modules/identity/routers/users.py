"""Rotas REST de contas: /api/v1/users."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, status

from app.modules.identity.models import Role, User
from app.modules.identity.repositories.user_repository import DuplicateEmailError
from app.modules.identity.routers.cookies import REFRESH_COOKIE_NAME
from app.modules.identity.schemas.users import (
    ChangeOwnPasswordRequest,
    CreateUserRequest,
    TemporaryPasswordRequest,
    UserResponse,
)
from app.modules.identity.services.account_service import (
    AccountService,
    AdminTargetError,
    SelfSuspensionError,
    UserNotFoundError,
    WrongCurrentPasswordError,
)
from app.modules.identity.services.authorization import (
    get_account_service,
    get_current_user,
    require_roles,
)
from app.shared.security import WeakPasswordError

router = APIRouter(prefix="/api/v1/users", tags=["users"])

ServiceDep = Annotated[AccountService, Depends(get_account_service)]
AdminDep = Annotated[User, Depends(require_roles(Role.ADMIN))]
CurrentUserDep = Annotated[User, Depends(get_current_user)]


def _weak_password(erro: WeakPasswordError) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(erro))


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Conta não encontrada")


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(body: CreateUserRequest, _: AdminDep, service: ServiceDep) -> UserResponse:
    """Cria um profissional com senha temporária (troca e 2FA no primeiro login)."""
    try:
        user = service.create_professional(body.email, body.name, body.temporary_password)
    except DuplicateEmailError:
        raise HTTPException(status.HTTP_409_CONFLICT, "E-mail já cadastrado") from None
    except WeakPasswordError as erro:
        raise _weak_password(erro) from None
    return UserResponse.model_validate(user)


@router.get("")
def list_users(_: AdminDep, service: ServiceDep) -> list[UserResponse]:
    """Lista as contas, somente com dados cadastrais e de status."""
    return [UserResponse.model_validate(u) for u in service.list_users()]


@router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_own_password(
    body: ChangeOwnPasswordRequest,
    user: CurrentUserDep,
    service: ServiceDep,
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE_NAME)] = None,
) -> None:
    """Troca a própria senha e revoga as demais sessões."""
    try:
        service.change_own_password(user, body.current_password, body.new_password, refresh_token)
    except WrongCurrentPasswordError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Senha atual incorreta") from None
    except WeakPasswordError as erro:
        raise _weak_password(erro) from None


@router.get("/{user_id}")
def get_user(user_id: uuid.UUID, _: AdminDep, service: ServiceDep) -> UserResponse:
    """Consulta uma conta."""
    try:
        return UserResponse.model_validate(service.get_user(user_id))
    except UserNotFoundError:
        raise _not_found() from None


@router.post("/{user_id}/suspend")
def suspend_user(user_id: uuid.UUID, admin: AdminDep, service: ServiceDep) -> UserResponse:
    """Suspende a conta e revoga suas sessões."""
    try:
        return UserResponse.model_validate(service.suspend(admin, user_id))
    except UserNotFoundError:
        raise _not_found() from None
    except SelfSuspensionError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "O admin não pode suspender a si mesmo"
        ) from None


@router.post("/{user_id}/reactivate")
def reactivate_user(user_id: uuid.UUID, _: AdminDep, service: ServiceDep) -> UserResponse:
    """Reativa a conta."""
    try:
        return UserResponse.model_validate(service.reactivate(user_id))
    except UserNotFoundError:
        raise _not_found() from None


@router.post("/{user_id}/reset-password")
def reset_password(
    user_id: uuid.UUID, body: TemporaryPasswordRequest, _: AdminDep, service: ServiceDep
) -> UserResponse:
    """Define senha temporária, revoga as sessões e exige troca no próximo login."""
    try:
        return UserResponse.model_validate(service.reset_password(user_id, body.temporary_password))
    except UserNotFoundError:
        raise _not_found() from None
    except WeakPasswordError as erro:
        raise _weak_password(erro) from None


@router.post("/{user_id}/reset-2fa")
def reset_two_factor(user_id: uuid.UUID, _: AdminDep, service: ServiceDep) -> UserResponse:
    """Invalida o 2FA de um profissional; o de admin só se recupera pela CLI."""
    try:
        return UserResponse.model_validate(service.reset_two_factor(user_id))
    except UserNotFoundError:
        raise _not_found() from None
    except AdminTargetError:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "O 2FA de um admin só é redefinido pela CLI"
        ) from None
