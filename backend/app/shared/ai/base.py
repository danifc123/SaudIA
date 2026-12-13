"""Contrato único dos provedores de IA. Nenhum módulo chama um provedor fora dele."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class AIMessage:
    """Mensagem de texto da conversa."""

    role: Literal["user", "assistant"]
    text: str


@dataclass(frozen=True)
class AIAttachment:
    """Arquivo (PDF ou imagem) enviado junto da última mensagem do usuário."""

    data: bytes
    mime_type: str


@dataclass(frozen=True)
class AIRequest:
    """Pedido de geração, igual para qualquer provedor."""

    messages: tuple[AIMessage, ...]
    system: str | None = None
    attachments: tuple[AIAttachment, ...] = field(default_factory=tuple)
    response_format: Literal["text", "json"] = "text"
    max_tokens: int = 1024
    timeout: float = 60.0


@dataclass(frozen=True)
class AIUsage:
    """Consumo de tokens informado pelo provedor."""

    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True)
class AIResponse:
    """Resultado da geração: texto (ou JSON em texto), consumo e modelo."""

    text: str
    model: str
    usage: AIUsage = field(default_factory=AIUsage)


class AIProvider(ABC):
    """Provedor de IA. Levanta subclasses de AIError em qualquer falha."""

    name: str

    @abstractmethod
    def generate(self, request: AIRequest) -> AIResponse:
        """Gera a resposta do pedido. Retorna AIResponse."""
