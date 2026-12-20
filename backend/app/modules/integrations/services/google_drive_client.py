"""Cliente HTTP do Google (OAuth e Drive, somente leitura).

A listagem traz só metadados; o conteúdo só é baixado por `download`, com limite de tamanho.

Erros viram `DriveError` com `code` padronizado e `retryable`; o corpo das respostas do Google
(que pode conter tokens ou nomes) nunca entra em mensagem de erro nem em log.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import Settings

DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.readonly"  # escopo único, fácil de trocar
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
FILES_URL = "https://www.googleapis.com/drive/v3/files"
FOLDER_MIME = "application/vnd.google-apps.folder"
TIMEOUT_SECONDS = 20.0
MAX_FOLDERS = 200
RATE_LIMIT_REASONS = {"rateLimitExceeded", "userRateLimitExceeded", "quotaExceeded"}


# region Erros
class DriveError(Exception):
    """Erro do Google com código padronizado. A mensagem é o próprio código."""

    code = "drive_unavailable"
    retryable = False

    def __init__(self) -> None:
        super().__init__(self.code)


class DriveAuthRevokedError(DriveError):
    """O Google recusou o token (revogado, expirado ou autorização incompleta)."""

    code = "drive_authorization_revoked"


class DriveFolderNotFoundError(DriveError):
    """A pasta não existe, não é uma pasta ou o profissional perdeu o acesso."""

    code = "drive_folder_not_found"


class DriveFolderTooLargeError(DriveError):
    """A pasta tem mais PDFs do que o limite suportado."""

    code = "drive_folder_too_large"


class DriveFileTooLargeError(DriveError):
    """O arquivo passa do tamanho máximo permitido para leitura."""

    code = "drive_file_too_large"


class DriveRateLimitError(DriveError):
    """Limite de uso do Google atingido; vale tentar de novo depois."""

    code = "drive_rate_limit"
    retryable = True


class DriveUnavailableError(DriveError):
    """Google fora do ar, resposta inesperada ou falha de rede; vale tentar de novo."""

    code = "drive_unavailable"
    retryable = True


# endregion


# region Tipos
@dataclass(frozen=True)
class GoogleOAuthConfig:
    """Credenciais do app OAuth no Google Cloud (vêm de variáveis de ambiente)."""

    client_id: str
    client_secret: str
    redirect_uri: str

    @classmethod
    def from_settings(cls, settings: Settings) -> "GoogleOAuthConfig":
        """Lê as credenciais das configurações. Só deve ser chamada com o Drive configurado."""
        return cls(
            str(settings.google_client_id),
            str(settings.google_client_secret),
            str(settings.google_redirect_uri),
        )


@dataclass(frozen=True)
class TokenGrant:
    """Resultado da troca do código: token de atualização (guardar) e de acesso (só memória)."""

    refresh_token: str
    access_token: str


@dataclass(frozen=True)
class DriveFolder:
    """Pasta do Drive: identificador e nome."""

    id: str
    name: str


@dataclass(frozen=True)
class DrivePdf:
    """Metadados de um PDF do Drive."""

    id: str
    name: str
    size_bytes: int | None
    modified_at: datetime | None


# endregion


class GoogleDriveClient:
    """Fala com o OAuth e a API do Drive pela REST, com `httpx` injetável nos testes."""

    def __init__(self, config: GoogleOAuthConfig, http_client: httpx.Client | None = None) -> None:
        self._config = config
        self._http = http_client or httpx.Client(timeout=TIMEOUT_SECONDS)

    # region OAuth

    def authorization_url(self, state: str) -> str:
        """Monta o endereço de autorização: somente leitura, acesso offline e consentimento."""
        query = urlencode(
            {
                "client_id": self._config.client_id,
                "redirect_uri": self._config.redirect_uri,
                "response_type": "code",
                "scope": DRIVE_SCOPE,
                "access_type": "offline",
                "prompt": "consent",
                "state": state,
            }
        )
        return f"{AUTH_URL}?{query}"

    def exchange_code(self, code: str) -> TokenGrant:
        """Troca o código por tokens. Levanta DriveError (sem token de atualização = revogada)."""
        data = self._post_form(
            TOKEN_URL,
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self._config.redirect_uri,
                **self._client_credentials(),
            },
        )
        refresh, access = data.get("refresh_token"), data.get("access_token")
        if not isinstance(refresh, str) or not isinstance(access, str):
            raise DriveAuthRevokedError
        return TokenGrant(refresh, access)

    def refresh_access_token(self, refresh_token: str) -> str:
        """Obtém um token de acesso novo. Levanta DriveAuthRevokedError se o Google recusar."""
        data = self._post_form(
            TOKEN_URL,
            {
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                **self._client_credentials(),
            },
        )
        access = data.get("access_token")
        if not isinstance(access, str):
            raise DriveAuthRevokedError
        return access

    def revoke(self, token: str) -> None:
        """Pede ao Google que revogue o token. Levanta DriveError em falha."""
        self._send("POST", REVOKE_URL, data={"token": token})

    # endregion

    # region Drive

    def get_folder(self, access_token: str, folder_id: str) -> DriveFolder:
        """Lê a pasta. Levanta DriveFolderNotFoundError se não existir ou não for pasta."""
        data = self._get_json(
            f"{FILES_URL}/{folder_id}",
            access_token,
            {"fields": "id,name,mimeType", "supportsAllDrives": "true"},
        )
        if data.get("mimeType") != FOLDER_MIME:
            raise DriveFolderNotFoundError
        return DriveFolder(str(data["id"]), str(data.get("name", "")))

    def list_folders(self, access_token: str, parent: str | None) -> list[DriveFolder]:
        """Lista as pastas dentro de `parent` (raiz se None), até o limite do seletor."""
        query = (
            f"'{parent or 'root'}' in parents and mimeType = '{FOLDER_MIME}' and trashed = false"
        )
        data = self._get_json(
            FILES_URL,
            access_token,
            {
                "q": query,
                "fields": "files(id,name)",
                "orderBy": "name",
                "pageSize": str(MAX_FOLDERS),
                "supportsAllDrives": "true",
                "includeItemsFromAllDrives": "true",
            },
        )
        return [DriveFolder(str(f["id"]), str(f.get("name", ""))) for f in data.get("files", [])]

    def list_pdfs(self, access_token: str, folder_id: str, *, max_files: int) -> list[DrivePdf]:
        """Lista só os metadados dos PDFs diretos da pasta (nunca o conteúdo).

        Percorre todas as páginas; levanta DriveFolderTooLargeError acima de `max_files`.
        """
        query = f"'{folder_id}' in parents and mimeType = 'application/pdf' and trashed = false"
        params = {
            "q": query,
            "fields": "nextPageToken,files(id,name,size,modifiedTime)",
            "pageSize": "1000",
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
        }
        files: list[DrivePdf] = []
        while True:
            data = self._get_json(FILES_URL, access_token, params)
            files.extend(_to_pdf(item) for item in data.get("files", []))
            if len(files) > max_files:
                raise DriveFolderTooLargeError
            token = data.get("nextPageToken")
            if not token:
                return files
            params = {**params, "pageToken": str(token)}

    def download(self, access_token: str, drive_file_id: str, *, max_bytes: int) -> bytes:
        """Baixa o conteúdo do arquivo em fluxo, sem nunca passar de `max_bytes`.

        Levanta DriveFileTooLargeError ao exceder o limite (pelo tamanho anunciado ou durante o
        fluxo) e os demais DriveError conforme a resposta do Google.
        """
        try:
            with self._http.stream(
                "GET",
                f"{FILES_URL}/{drive_file_id}",
                params={"alt": "media", "supportsAllDrives": "true"},
                headers={"Authorization": f"Bearer {access_token}"},
            ) as response:
                if not response.is_success:
                    response.read()
                    raise _error_for(response)
                return _read_limited(response, max_bytes)
        except httpx.HTTPError:
            raise DriveUnavailableError from None

    # endregion

    # region Transporte

    def _client_credentials(self) -> dict[str, str]:
        return {
            "client_id": self._config.client_id,
            "client_secret": self._config.client_secret,
        }

    def _get_json(self, url: str, access_token: str, params: dict[str, str]) -> dict[str, Any]:
        response = self._send(
            "GET", url, params=params, headers={"Authorization": f"Bearer {access_token}"}
        )
        return _json(response)

    def _post_form(self, url: str, data: dict[str, str]) -> dict[str, Any]:
        return _json(self._send("POST", url, data=data))

    def _send(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        """Envia o pedido e traduz qualquer falha em DriveError (sem repetir o corpo)."""
        try:
            response = self._http.request(method, url, **kwargs)
        except httpx.HTTPError:
            raise DriveUnavailableError from None
        if response.is_success:
            return response
        raise _error_for(response)

    # endregion


def _json(response: httpx.Response) -> dict[str, Any]:
    """Lê o corpo como objeto JSON. Levanta DriveUnavailableError se vier outra coisa."""
    try:
        data = response.json()
    except ValueError:
        raise DriveUnavailableError from None
    if not isinstance(data, dict):
        raise DriveUnavailableError
    return data


def _read_limited(response: httpx.Response, max_bytes: int) -> bytes:
    """Lê o corpo aos pedaços e para ao passar do limite, sem carregar o excedente."""
    announced = response.headers.get("content-length", "")
    if announced.isdigit() and int(announced) > max_bytes:
        raise DriveFileTooLargeError
    content = bytearray()
    for chunk in response.iter_bytes():
        content.extend(chunk)
        if len(content) > max_bytes:
            raise DriveFileTooLargeError
    return bytes(content)


def _error_for(response: httpx.Response) -> DriveError:
    """Escolhe o erro padronizado pelo status e pelo motivo, sem expor o corpo."""
    status = response.status_code
    body = _safe_body(response)
    if status == 401 or body.get("error") == "invalid_grant":
        return DriveAuthRevokedError()
    if status == 404:
        return DriveFolderNotFoundError()
    if status == 403:
        return (
            DriveRateLimitError()
            if _reasons(body) & RATE_LIMIT_REASONS
            else DriveFolderNotFoundError()
        )
    if status == 429:
        return DriveRateLimitError()
    return DriveUnavailableError()


def _safe_body(response: httpx.Response) -> dict[str, Any]:
    try:
        data = response.json()
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _reasons(body: dict[str, Any]) -> set[str]:
    error = body.get("error")
    errors = error.get("errors", []) if isinstance(error, dict) else []
    return {str(e.get("reason")) for e in errors if isinstance(e, dict)}


def _to_pdf(item: dict[str, Any]) -> DrivePdf:
    size, modified = item.get("size"), item.get("modifiedTime")
    return DrivePdf(
        id=str(item["id"]),
        name=str(item.get("name", "")),
        size_bytes=int(size) if size is not None else None,
        modified_at=datetime.fromisoformat(modified.replace("Z", "+00:00")) if modified else None,
    )
