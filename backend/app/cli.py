"""Comandos de operação: criação do primeiro admin e recuperação do 2FA de um admin.

Uso: python -m app.cli create-admin --email E --name N   (a senha é pedida de forma interativa)
     python -m app.cli reset-2fa --email E
"""

import argparse
import getpass
import sys
from collections.abc import Callable, Sequence

from sqlalchemy.orm import Session

from app.database import get_session_factory
from app.modules.identity.repositories.user_repository import DuplicateEmailError
from app.modules.identity.services.account_service import AccountService, UserNotFoundError
from app.shared.security import WeakPasswordError


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-admin", help="Cria uma conta admin")
    create.add_argument("--email", required=True)
    create.add_argument("--name", required=True)
    reset = commands.add_parser("reset-2fa", help="Invalida o 2FA de uma conta")
    reset.add_argument("--email", required=True)
    return parser


def _fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


def _create_admin(
    service: AccountService, args: argparse.Namespace, read: Callable[[str], str]
) -> int:
    password = read("Senha do admin: ")
    try:
        service.create_admin(args.email, args.name, password)
    except WeakPasswordError as erro:
        return _fail(str(erro))
    except DuplicateEmailError:
        return _fail("Já existe uma conta com este e-mail.")
    print("Admin criado. O 2FA será exigido no primeiro login.")
    return 0


def _reset_two_factor(service: AccountService, args: argparse.Namespace) -> int:
    try:
        service.reset_two_factor_by_email(args.email)
    except UserNotFoundError:
        return _fail("Conta não encontrada.")
    print("2FA invalidado e sessões revogadas. O próximo login exige novo cadastro.")
    return 0


def run(
    argv: Sequence[str],
    *,
    session: Session,
    read_password: Callable[[str], str] = getpass.getpass,
) -> int:
    """Executa um comando. Retorna o código de saída (0 = sucesso)."""
    args = _build_parser().parse_args(argv)
    service = AccountService(session)
    if args.command == "create-admin":
        return _create_admin(service, args, read_password)
    return _reset_two_factor(service, args)


def main() -> int:
    """Ponto de entrada do módulo: abre a sessão real e delega para `run`."""
    with get_session_factory()() as session:
        return run(sys.argv[1:], session=session)


if __name__ == "__main__":
    raise SystemExit(main())
