"""Relógio controlável para testes."""

from datetime import UTC, datetime, timedelta


class RelogioFalso:
    """Relógio fixo que o teste pode avançar."""

    def __init__(self) -> None:
        self.agora = datetime(2026, 12, 13, 12, 0, 5, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.agora

    def avancar(self, **delta: float) -> None:
        """Avança o relógio."""
        self.agora += timedelta(**delta)
