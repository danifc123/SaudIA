"""Normalização de texto para comparar nomes e números sem perder o texto original.

Compara-se sempre o texto normalizado (sem acento, em minúsculas e com espaços colapsados),
mas a troca é feita no texto original, trecho a trecho, para o resto do documento não mudar.
"""

import unicodedata
from dataclasses import dataclass

Span = tuple[int, int]  # [início, fim) no texto original


@dataclass(frozen=True)
class Normalized:
    """Texto normalizado e, para cada caractere dele, o trecho de onde veio no original."""

    original: str
    text: str
    spans: tuple[Span, ...]

    def original_slice(self, start: int, end: int) -> str:
        """Retorna o trecho do texto original que corresponde a [start, end) do normalizado."""
        if start >= end:
            return ""
        return self.original[self.spans[start][0] : self.spans[end - 1][1]]

    def substitute(self, replacements: list[tuple[int, int, str]]) -> str:
        """Troca trechos [início, fim) do normalizado por códigos, no texto original.

        As trocas que se sobrepõem a uma já aplicada são ignoradas. Retorna o texto novo; o
        que está fora dos trechos trocados fica exatamente como estava.
        """
        pieces: list[str] = []
        cursor = 0
        last_end = 0
        for start, end, code in sorted(replacements, key=lambda item: (item[0], -item[1])):
            if start < last_end or start >= end:
                continue
            first, last = self.spans[start][0], self.spans[end - 1][1]
            pieces.append(self.original[cursor:first])
            pieces.append(code)
            cursor, last_end = last, end
        pieces.append(self.original[cursor:])
        return "".join(pieces)


def normalize(original: str) -> Normalized:
    """Normaliza o texto (sem acento, sem diferenciar caixa, espaços colapsados) com o mapa."""
    chars: list[str] = []
    spans: list[Span] = []
    index, size = 0, len(original)
    while index < size:
        if original[index].isspace():
            end = index + 1
            while end < size and original[end].isspace():
                end += 1
            chars.append(" ")
            spans.append((index, end))
            index = end
            continue
        end = index + 1
        while end < size and unicodedata.category(original[end]) == "Mn":
            end += 1  # acento decomposto pertence ao caractere anterior
        for part in unicodedata.normalize("NFKD", original[index]):
            if unicodedata.category(part) == "Mn":
                continue
            for folded in part.casefold():
                chars.append(folded)
                spans.append((index, end))
        index = end
    return Normalized(original, "".join(chars), tuple(spans))
