"""Padrões de identificadores genéricos (CPF, e-mail e telefone) sobre o texto normalizado.

São conservadores no sentido certo: na dúvida, trocam a mais. Números comuns (horas, datas,
protocolos curtos, CID) não casam porque exigem a pontuação ou o tamanho típicos de cada tipo.
"""

import re

CPF = "CPF"
EMAIL = "EMAIL"
PHONE = "TELEFONE"

_PHONE_FORMS = (
    r"(?:\+55\s?)?\(\d{2}\)\s?9?\d{4}[-\s]?\d{4}",  # (11) 98765-4321 e (11)987654321
    r"\+55\s?\d{2}\s?9?\d{4}[-\s]?\d{4}",  # +55 11 98765-4321
    r"(?<![\d\-])9?\d{4}-\d{4}",  # 98765-4321 (só com hífen, para não pegar número solto)
)

PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (CPF, re.compile(r"(?<![\d.\-])(?:\d{3}\.\d{3}\.\d{3}-\d{2}|\d{11})(?![\d\-])")),
    (EMAIL, re.compile(r"(?<![\w.+\-])[\w.+\-]+@[a-z0-9\-]+(?:\.[a-z0-9\-]+)*\.[a-z]{2,}")),
    (PHONE, re.compile(r"(?:" + "|".join(_PHONE_FORMS) + r")(?!\d)")),
)


def canonical(kind: str, value: str) -> str:
    """Forma comparável do valor: só dígitos para CPF e telefone, minúsculas para e-mail."""
    return value.lower() if kind == EMAIL else re.sub(r"\D", "", value)
