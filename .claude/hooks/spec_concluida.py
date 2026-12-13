"""Hook PostToolUse: ao marcar a última tarefa de uma mudança OpenSpec, roda a checagem mecânica.

Lê o evento do Claude Code na entrada padrão. Só age quando o arquivo editado é o `tasks.md` de
uma mudança ativa e não resta nenhum `- [ ]`. Devolve o resultado do `check_rules.py` e o lembrete
de rodar `/revisar-spec` como contexto adicional. Em qualquer outro caso, não imprime nada.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
TASKS = re.compile(r"openspec/changes/(?!archive/)([^/]+)/tasks\.md$")


def commit_da_proposta(mudanca: str) -> str | None:
    """Commit que criou a proposta da mudança (base da revisão). Retorna o hash ou None."""
    saida = subprocess.run(
        ["git", "log", "--diff-filter=A", "--format=%H", "-1", "--",
         f"openspec/changes/{mudanca}/proposal.md"],
        cwd=RAIZ, capture_output=True, text=True,
    ).stdout.strip()
    return f"{saida}^" if saida else None


def main() -> None:
    """Decide se a spec acabou e, se sim, devolve a checagem mecânica ao Claude."""
    evento = json.load(sys.stdin)
    caminho = str(evento.get("tool_input", {}).get("file_path", "")).replace("\\", "/")
    achado = TASKS.search(caminho)
    arquivo = Path(caminho)
    if not achado or not arquivo.is_file():
        return
    texto = arquivo.read_text(encoding="utf-8")
    if "- [x]" not in texto.lower() or "- [ ]" in texto:
        return
    mudanca = achado.group(1)
    base = commit_da_proposta(mudanca)
    comando = [sys.executable, str(RAIZ / ".claude/skills/revisar-spec/scripts/check_rules.py")]
    resultado = subprocess.run(
        comando + (["--base", base] if base else []), cwd=RAIZ, capture_output=True, text=True,
        encoding="utf-8",
    )
    contexto = (
        f"Spec '{mudanca}' com todas as tarefas concluídas. Checagem mecânica:\n"
        f"{resultado.stdout.strip()}\n"
        "Próximo passo: rodar /revisar-spec (agente revisor sobre o diff) antes do verify."
    )
    sys.stdout.write(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PostToolUse", "additionalContext": contexto}}))


if __name__ == "__main__":
    main()
