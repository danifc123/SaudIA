"""Troca os identificadores do paciente por códigos e devolve os valores na restauração.

O mapa entre códigos e valores vive só na memória do objeto; nada aqui grava log.
"""

import re
from dataclasses import dataclass
from datetime import date

from app.shared.pseudonymization import generic_patterns
from app.shared.pseudonymization.normalization import Normalized, normalize
from app.shared.pseudonymization.patient_patterns import (
    birth_date_pattern,
    name_patterns,
    number_pattern,
)

_CODE = re.compile(r"\[[A-Z]+_\d+\]")
PATIENT_CODE = "[PACIENTE_1]"
NUMBER_CODE = "[IDENTIFICADOR_1]"
BIRTH_CODE = "[NASCIMENTO_1]"


@dataclass(frozen=True)
class Subject:
    """Identificadores conhecidos do paciente do laudo."""

    name: str
    identification_number: str | None = None
    birth_date: date | None = None


class Pseudonymizer:
    """Pseudonimiza textos de um laudo com os mesmos códigos e restaura os resultados."""

    def __init__(self, subject: Subject) -> None:
        self._patterns: list[tuple[re.Pattern[str], str]] = []
        self._values: dict[str, str] = {}
        self._generic_codes: dict[tuple[str, str], str] = {}
        self._leak_patterns: list[re.Pattern[str]] = []
        self._add_subject(subject)

    # region Troca

    def apply(self, text: str) -> str:
        """Retorna o texto com os identificadores do paciente trocados por códigos."""
        normalized = normalize(text)
        replacements = [
            (match.start(), match.end(), code)
            for pattern, code in self._patterns
            for match in pattern.finditer(normalized.text)
        ]
        replacements.extend(self._generic_replacements(normalized, replacements))
        return normalized.substitute(replacements)

    def _generic_replacements(
        self, normalized: Normalized, taken: list[tuple[int, int, str]]
    ) -> list[tuple[int, int, str]]:
        """Acha CPF, e-mail e telefone fora dos trechos do paciente e dá um código a cada valor.

        Os códigos são numerados por valor distinto, na ordem em que aparecem no laudo.
        """
        candidates = sorted(
            (match.start(), match.end(), kind)
            for kind, pattern in generic_patterns.PATTERNS
            for match in pattern.finditer(normalized.text)
        )
        occupied = [(start, end) for start, end, _ in taken]
        found: list[tuple[int, int, str]] = []
        for start, end, kind in candidates:
            # O e-mail inteiro vale mais que um nome do paciente dentro dele.
            overlaps = any(
                start < other_end and other_start < end for other_start, other_end in occupied
            )
            if overlaps and kind != generic_patterns.EMAIL:
                continue
            occupied.append((start, end))
            value = normalized.original_slice(start, end)
            found.append((start, end, self._generic_code(kind, value)))
        return found

    def _generic_code(self, kind: str, value: str) -> str:
        """Retorna o código do valor (`[CPF_1]`), criando o próximo número se for novo."""
        key = (kind, generic_patterns.canonical(kind, value))
        if key not in self._generic_codes:
            number = sum(1 for known_kind, _ in self._generic_codes if known_kind == kind) + 1
            code = f"[{kind}_{number}]"
            self._generic_codes[key] = code
            self._values[code] = value
        return self._generic_codes[key]

    # endregion

    # region Restauração

    def restore(self, text: str) -> str:
        """Retorna o texto com cada código desta instância trocado pelo valor original.

        Códigos desconhecidos (de outra instância ou inventados pela IA) ficam como estão.
        """
        return _CODE.sub(lambda match: self._values.get(match.group(0), match.group(0)), text)

    # endregion

    # region Verificação

    def leaked(self, text: str) -> bool:
        """Indica se o nome (inteiro ou em parte), o número ou o nascimento ainda aparecem no texto.

        Serve de trava antes do envio à IA: se algo sobrou, o envio deve ser abortado.
        """
        normalized = normalize(text).text
        return any(pattern.search(normalized) for pattern in self._leak_patterns)

    # endregion

    def _add_subject(self, subject: Subject) -> None:
        """Registra os padrões e os valores de restauração do paciente."""
        name = " ".join(subject.name.split())
        self._values[PATIENT_CODE] = name
        name_forms = name_patterns(normalize(name).text)
        for pattern in name_forms:
            self._patterns.append((pattern, PATIENT_CODE))
            self._leak_patterns.append(pattern)
        number = (subject.identification_number or "").strip()
        if number:
            self._values[NUMBER_CODE] = number
            number_form = number_pattern(normalize(number).text)
            self._leak_patterns.append(number_form)
            self._patterns.append((number_form, NUMBER_CODE))
        if subject.birth_date is not None:
            self._values[BIRTH_CODE] = subject.birth_date.strftime("%d/%m/%Y")
            birth_form = birth_date_pattern(subject.birth_date)
            self._leak_patterns.append(birth_form)
            self._patterns.append((birth_form, BIRTH_CODE))
