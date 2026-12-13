"""Checagem mecânica das regras do AGENTS.md do SaudIA (sem IA, sem custo de tokens).

Uso: python .claude/skills/revisar-spec/scripts/check_rules.py [--base REF]
Sem --base, olha todo o backend. Com --base, só os arquivos alterados desde REF.
Sai com código 1 se houver achado.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[4]
APP = RAIZ / "backend" / "app"
TESTES = RAIZ / "backend" / "tests"
PROVEDORES_DE_IA = re.compile(
    r"^\s*(import|from)\s+(anthropic|openai|google\.generativeai|google\.genai)\b"
    r"|api\.anthropic\.com|api\.openai\.com|generativelanguage\.googleapis\.com"
)
IMPORT_ENTRE_MODULOS = re.compile(
    r"^\s*from\s+app\.modules\.(\w+)\.(repositories|models)\b", re.MULTILINE
)
QUERY_EM_SERVICE = re.compile(r"^\s*from\s+sqlalchemy(\.\w+)*\s+import\s+.*\b(select|text|insert|update|delete)\b", re.MULTILINE)
LOG_COM_CONTEUDO = re.compile(r"logger\.\w+\(\s*f[\"']")


def arquivos(base: str | None) -> list[Path]:
    """Arquivos .py do backend a verificar (todos, ou só os alterados desde `base`)."""
    todos = [*APP.rglob("*.py"), *TESTES.rglob("*.py")]
    if not base:
        return todos
    saida = subprocess.run(
        ["git", "diff", "--name-only", base, "--", "backend"],
        cwd=RAIZ, capture_output=True, text=True, check=True,
    ).stdout.split()
    alterados = {(RAIZ / nome).resolve() for nome in saida}
    return [a for a in todos if a.resolve() in alterados]


def modulo_de(caminho: Path) -> str | None:
    """Nome do módulo dono do arquivo (app/modules/<nome>/...), ou None."""
    partes = caminho.relative_to(APP).parts if APP in caminho.parents else ()
    return partes[1] if len(partes) > 1 and partes[0] == "modules" else None


def verificar(caminho: Path) -> list[str]:
    """Achados de um arquivo, no formato 'arquivo: regra'."""
    texto = caminho.read_text(encoding="utf-8")
    nome = caminho.relative_to(RAIZ).as_posix()
    achados: list[str] = []
    em_app = APP in caminho.parents
    if em_app:
        dono = modulo_de(caminho)
        if dono:
            for m in IMPORT_ENTRE_MODULOS.finditer(texto):
                if m.group(1) != dono:
                    gravidade = "ERRO" if m.group(2) == "repositories" else "aviso"
                    achados.append(
                        f"{nome}: [{gravidade}] importa {m.group(2)} do módulo '{m.group(1)}'"
                        " (AGENTS 3)"
                    )
        if "shared/ai" not in nome and PROVEDORES_DE_IA.search(texto):
            achados.append(f"{nome}: chama provedor de IA fora de shared/ai (AGENTS 11)")
        if "/services/" in nome and QUERY_EM_SERVICE.search(texto):
            achados.append(f"{nome}: service com query direta; usar repository (AGENTS 3)")
        if LOG_COM_CONTEUDO.search(texto):
            achados.append(f"{nome}: log com f-string; conferir se não vaza conteúdo (AGENTS 4)")
    elif caminho.name.startswith("test_"):
        for teste in re.findall(r"^def (test_\w+)\(", texto, re.MULTILINE):
            if not teste.startswith("test_deveria_"):
                achados.append(f"{nome}: teste '{teste}' fora do padrão test_deveria_* (AGENTS 7)")
        if "def test_" in texto and "# Arrange" not in texto:
            achados.append(f"{nome}: testes sem marcação AAA '# Arrange' (AGENTS 7)")
    return achados


def main() -> int:
    """Roda as checagens e imprime os achados. Retorna 1 se houver algum."""
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", help="ref do git; verifica só o que mudou desde ela")
    args = parser.parse_args()
    achados = [a for c in arquivos(args.base) for a in verificar(c)]
    print("\n".join(achados) if achados else "Nenhum achado mecânico.")
    return 1 if any("[aviso]" not in a for a in achados) else 0


if __name__ == "__main__":
    sys.exit(main())
