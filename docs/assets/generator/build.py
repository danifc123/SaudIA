import sys, os
sys.path.insert(0, os.path.dirname(__file__))
OUT = "D:/SaudIA/docs/assets"
import importlib
mods = sys.argv[1:] or ["d_flow"]
from d_flow import fluxo
from d_arch import arquitetura
from d_more import modulos, sequencia
from d_rest import pseudonimizacao, isolamento, fila, desenvolvimento, roadmap, banner
jobs = {"pseudonimizacao": pseudonimizacao, "isolamento-lgpd": isolamento, "fila-tarefas": fila, "desenvolvimento": desenvolvimento, "roadmap": roadmap, "banner": banner, "modulos": modulos, "sequencia-geracao": sequencia, "fluxo-laudo": fluxo, "arquitetura": arquitetura}
def run(names=None):
    for name, fn in jobs.items():
        if names and name not in names: continue
        for th in ("dark", "light"):
            open(f"{OUT}/{name}-{th}.svg", "w", encoding="utf-8", newline="\n").write(fn(th))
            print("ok", name, th)
if __name__ == "__main__": run()
