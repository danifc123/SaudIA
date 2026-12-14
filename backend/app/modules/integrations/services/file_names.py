"""Leitura do nome de arquivo no padrão `Nome do Paciente - 0123.pdf` (número opcional)."""

import re
from dataclasses import dataclass

_WITH_NUMBER = re.compile(r"(.*) - (\d+)")  # `.*` é guloso: divide no último separador
_EXTENSION = ".pdf"


@dataclass(frozen=True)
class ParsedFileName:
    """Nome do paciente e número de identificação (quando o arquivo traz um)."""

    patient_name: str
    identification_number: str | None


def parse_file_name(file_name: str) -> ParsedFileName | None:
    """Extrai nome e número do arquivo. Retorna None se não for PDF ou ficar sem nome.

    Divide no último " - " e só trata o sufixo como número se ele tiver apenas dígitos;
    caso contrário o nome inteiro é o nome do paciente. Espaços repetidos são colapsados.
    """
    if not file_name.lower().endswith(_EXTENSION):
        return None
    stem = " ".join(file_name[: -len(_EXTENSION)].split())
    match = _WITH_NUMBER.fullmatch(f" {stem}")  # espaço inicial permite " - 0123" sem nome
    name, number = (match.group(1).strip(), match.group(2)) if match else (stem, None)
    return ParsedFileName(name, number) if name else None
