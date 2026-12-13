"""Erros padronizados dos provedores de IA. As mensagens nunca levam chave, prompt ou resposta."""


class AIError(Exception):
    """Erro base. `retryable` indica se vale tentar a chamada de novo."""

    retryable = False
    code = "ai_error"

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.default_message)

    default_message = "Falha na chamada ao provedor de IA"


class AIAuthenticationError(AIError):
    """O provedor recusou a chave."""

    code = "ai_invalid_key"
    default_message = "Chave de API recusada pelo provedor"


class AIRateLimitError(AIError):
    """Limite de uso do provedor excedido."""

    retryable = True
    code = "ai_rate_limit"
    default_message = "Limite de uso do provedor excedido"


class AIUnavailableError(AIError):
    """Provedor indisponível ou com erro de servidor."""

    retryable = True
    code = "ai_unavailable"
    default_message = "Provedor de IA indisponível"


class AITimeoutError(AIError):
    """O provedor não respondeu dentro do tempo limite."""

    retryable = True
    code = "ai_timeout"
    default_message = "Tempo esgotado ao chamar o provedor de IA"


class AIInvalidResponseError(AIError):
    """Resposta ou requisição em formato que o provedor ou o sistema não aceita."""

    code = "ai_invalid_response"
    default_message = "Resposta inválida do provedor de IA"


class AIUnsupportedProviderError(AIError):
    """Nome de provedor fora da lista suportada."""

    code = "ai_unsupported_provider"
    default_message = "Provedor de IA não suportado"
