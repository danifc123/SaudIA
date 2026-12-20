"""Padrões de busca dos identificadores do paciente, sobre o texto já normalizado.

Todos os padrões esperam texto normalizado (minúsculas, sem acento, espaços colapsados) e só
casam palavras inteiras, para não trocar "maria" dentro de "mariana" nem "0123" dentro de "10123".
"""

import re
from datetime import date

MIN_PART_LENGTH = 3
PARTICLES = frozenset({"da", "de", "do", "das", "dos", "e"})
MONTHS = (
    "janeiro",
    "fevereiro",
    "marco",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
)


def _whole(pattern: str) -> re.Pattern[str]:
    """Compila o padrão exigindo limite de palavra dos dois lados."""
    return re.compile(rf"(?<!\w)(?:{pattern})(?!\w)")


def name_patterns(normalized_name: str) -> list[re.Pattern[str]]:
    """Padrões do nome completo e de cada parte do nome (3 ou mais letras, sem partículas)."""
    tokens = normalized_name.split()
    patterns = [_whole(re.escape(normalized_name))]
    for token in tokens:
        if len(token) >= MIN_PART_LENGTH and token not in PARTICLES:
            patterns.append(_whole(re.escape(token)))
    return patterns


def number_pattern(normalized_number: str) -> re.Pattern[str]:
    """Padrão do número de identificação, só quando aparece isolado."""
    return _whole(re.escape(normalized_number))


def birth_date_pattern(birth_date: date) -> re.Pattern[str]:
    """Padrão da data de nascimento nos formatos usuais (numéricos, ISO e por extenso)."""
    day, month, year = birth_date.day, birth_date.month, birth_date.year
    short_year = f"{year % 100:02d}"
    separator = r"[/.\-]"
    forms = [
        rf"0?{day}{separator}0?{month}{separator}(?:{year}|{short_year})",
        rf"{year}-0?{month}-0?{day}",
        rf"0?{day} de {MONTHS[month - 1]} de {year}",
    ]
    return re.compile(r"(?<![\w/.\-])(?:" + "|".join(forms) + r")(?![\w/])")
