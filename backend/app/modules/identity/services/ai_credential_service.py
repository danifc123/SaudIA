"""Credencial de IA do profissional e acesso público ao provedor já configurado.

A chave de API só existe em texto aberto na memória, durante a chamada ao provedor.
"""

import ipaddress
import uuid
from urllib.parse import urlparse

import httpx
from sqlalchemy.orm import Session

from app.config import Settings
from app.modules.identity.models import AICredential
from app.modules.identity.repositories.ai_credential_repository import AICredentialRepository
from app.shared.ai.base import AIMessage, AIProvider, AIRequest
from app.shared.ai.errors import AIError, AIUnsupportedProviderError
from app.shared.ai.registry import REAL_PROVIDERS, create_provider
from app.shared.crypto import decrypt, encrypt
from app.shared.security_log import log_security_event

FAKE_PROVIDER = "fake"
KEY_SUFFIX_LENGTH = 4
TEST_PROMPT = "Responda apenas: ok"


class AICredentialNotFoundError(Exception):
    """O profissional ainda não cadastrou a credencial de IA."""


class InvalidAICredentialError(ValueError):
    """Provedor desconhecido ou endereço base fora das regras."""


def mask_key(suffix: str) -> str:
    """Mostra só o final da chave. Retorna o texto mascarado."""
    return f"••••{suffix}"


def validate_base_url(base_url: str | None) -> str | None:
    """Aceita https, ou http apenas para localhost, nomes internos e IPs privados.

    Retorna o endereço sem barra final; levanta InvalidAICredentialError se não servir.
    """
    if not base_url:
        return None
    partes = urlparse(base_url.strip())
    host = partes.hostname or ""
    if partes.scheme not in ("http", "https") or not host or partes.username or partes.password:
        raise InvalidAICredentialError("Endereço base inválido")
    if partes.scheme == "http" and not _is_internal_host(host):
        raise InvalidAICredentialError("Endereço base sem HTTPS só é aceito em rede interna")
    return base_url.strip().rstrip("/")


def _is_internal_host(host: str) -> bool:
    """Indica se o host é loopback, IP privado ou nome sem ponto (rede do Docker)."""
    if host == "localhost" or "." not in host:
        return True
    try:
        endereco = ipaddress.ip_address(host)
    except ValueError:
        return False
    return endereco.is_loopback or endereco.is_private


class AICredentialService:
    """Casos de uso da credencial de IA de um profissional (o dono)."""

    def __init__(
        self,
        session: Session,
        owner_id: uuid.UUID,
        encryption_key: str,
        *,
        allow_fake: bool = False,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._owner_id = owner_id
        self._key = encryption_key
        self._allow_fake = allow_fake
        self._http_client = http_client
        self._session = session
        self._credentials = AICredentialRepository(session)

    @classmethod
    def from_settings(
        cls, session: Session, owner_id: uuid.UUID, settings: Settings
    ) -> "AICredentialService":
        """Monta o service do dono com a chave e a política de provedor falso do ambiente."""
        return cls(
            session, owner_id, settings.encryption_key, allow_fake=not settings.is_production
        )

    # region Cadastro

    def get(self) -> AICredential:
        """Retorna a credencial do dono. Levanta AICredentialNotFoundError."""
        credential = self._credentials.get(self._owner_id)
        if credential is None:
            raise AICredentialNotFoundError
        return credential

    def exists(self) -> bool:
        """Indica se o dono já cadastrou a credencial. Retorna True ou False."""
        return self._credentials.get(self._owner_id) is not None

    def save(self, provider: str, model: str, api_key: str, base_url: str | None) -> AICredential:
        """Cadastra ou substitui a credencial. Retorna o registro (InvalidAICredentialError)."""
        if provider not in self._supported_providers():
            raise InvalidAICredentialError("Provedor não suportado")
        if provider == "openai_compatible" and not (base_url or "").strip():
            raise InvalidAICredentialError("O endereço base é obrigatório neste provedor")
        model, api_key = model.strip(), api_key.strip()
        if not model or not api_key:
            raise InvalidAICredentialError("Modelo e chave são obrigatórios")
        credential = self._credentials.get(self._owner_id) or AICredential(owner_id=self._owner_id)
        credential.provider = provider
        credential.model = model
        credential.base_url = validate_base_url(base_url)
        credential.encrypted_api_key = encrypt(api_key, self._key)
        credential.key_suffix = api_key[-KEY_SUFFIX_LENGTH:]
        saved = self._credentials.save(credential)
        self._session.commit()
        log_security_event("ai_credential_saved", result="ok", user_id=self._owner_id)
        return saved

    def delete(self) -> None:
        """Remove a credencial do dono. Levanta AICredentialNotFoundError."""
        self._credentials.delete(self.get())
        self._session.commit()
        log_security_event("ai_credential_deleted", result="ok", user_id=self._owner_id)

    # endregion

    # region Uso

    def provider(self) -> AIProvider:
        """Retorna o provedor pronto do profissional, sem expor a chave.

        Levanta AICredentialNotFoundError sem credencial.
        """
        credential = self.get()
        return create_provider(
            credential.provider,
            model=credential.model,
            api_key=decrypt(credential.encrypted_api_key, self._key),
            base_url=credential.base_url,
            allow_fake=self._allow_fake,
            client=self._http_client,
        )

    def test_connection(self) -> str | None:
        """Chamada mínima, sem dado clínico. Retorna None se deu certo ou o código do erro."""
        try:
            self.provider().generate(
                AIRequest(messages=(AIMessage("user", TEST_PROMPT),), max_tokens=16, timeout=20.0)
            )
        except AIUnsupportedProviderError as erro:
            return erro.code
        except AIError as erro:
            log_security_event("ai_credential_test", result=erro.code, user_id=self._owner_id)
            return erro.code
        log_security_event("ai_credential_test", result="ok", user_id=self._owner_id)
        return None

    # endregion

    def _supported_providers(self) -> tuple[str, ...]:
        return (*REAL_PROVIDERS, FAKE_PROVIDER) if self._allow_fake else REAL_PROVIDERS
