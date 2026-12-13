"""Provedor falso e determinístico, sem rede, para testes e desenvolvimento."""

from app.shared.ai.base import AIProvider, AIRequest, AIResponse, AIUsage

RESPOSTA_PADRAO = "[resposta simulada]"


class FakeProvider(AIProvider):
    """Devolve sempre o mesmo texto e guarda os pedidos recebidos para conferência."""

    name = "fake"

    def __init__(self, *, model: str = "fake-model", response: str = RESPOSTA_PADRAO) -> None:
        self.model = model
        self.response = response
        self.requests: list[AIRequest] = []

    def generate(self, request: AIRequest) -> AIResponse:
        """Registra o pedido e retorna a resposta fixa."""
        self.requests.append(request)
        return AIResponse(text=self.response, model=self.model, usage=AIUsage(0, 0))
