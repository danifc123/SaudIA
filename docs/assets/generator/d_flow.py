from lib import *

def fluxo(theme):
    D = 20
    d = Doc(1180, 640, theme, "Fluxo do laudo ponta a ponta",
            "Dez etapas: o admin cadastra a conta; o profissional importa o PDF do modelo; a IA lê o PDF e monta o template; o profissional marca campos fixos e variáveis; conecta a pasta do Google Drive somente leitura; confirma os arquivos; a pseudonimização troca identificadores por códigos; a IA preenche só os campos variáveis; o profissional revisa o rascunho no editor; exporta em PDF ou Word. Importar PDF, ler Drive e gerar laudo rodam na fila em segundo plano.")
    d.css += BASE_FLOW
    stage_css(d, 10, D, "amber")
    T = d.T
    header(d, "FLUXO PONTA A PONTA · CONCEITO", "Do modelo em PDF ao laudo exportado", "Cada etapa acende na ordem em que acontece. A IA gera rascunho; quem emite o laudo é o profissional.")
    chip(d, 880, 40, "fila = roda em segundo plano", "blue"); chip(d, 880, 68, "humano = decisão do profissional", "amber")
    steps = [
     ("administrador", ["Admin cadastra", "a conta"], ["Gerencia contas, planos", "e acessos"], "amber", [("organizations","amber")]),
     ("pdf-modelo", ["Profissional importa", "o PDF do modelo"], ["Vários modelos por", "profissional"], "blue", [("templates","blue"),("fila","blue")]),
     ("ia", ["IA lê o PDF e", "monta o template"], ["Layout, fontes, cores,", "logo, tabelas e campos"], "teal", [("shared/ai","teal"),("fila","blue")]),
     ("template-campos", ["Marca o que é", "fixo e variável"], ["Revisa o template e", "o que muda por paciente"], "blue", [("templates","blue"),("humano","amber")]),
     ("drive-somente-leitura", ["Conecta a pasta", "do Google Drive"], ["Acesso somente leitura"], "teal", [("integrations","teal"),("fila","blue")]),
     ("revisao-humana", ["Confirma quais", "arquivos usar"], ["Fora do padrão de nome:", "associação manual"], "amber", [("humano","amber")]),
     ("pseudonimizacao", ["Pseudonimização", "antes da IA"], ["Nome e CPF viram", "[PACIENTE_1]"], "teal", []),
     ("ia", ["IA preenche só os", "campos variáveis"], ["Chave de IA própria", "do profissional"], "teal", [("shared/ai","teal"),("fila","blue")]),
     ("editor", ["Rascunho e revisão", "no editor interno"], ["A IA nunca emite o", "laudo final"], "amber", [("reports","amber"),("humano","amber")]),
     ("exportar", ["Exporta em", "PDF ou Word"], ["Só depois da aprovação", "do profissional"], "blue", [("reports","blue")]),
    ]
    W, H, GAP, X0 = 190, 172, 38, 39
    ys = (130, 350)
    pos = []
    for i, st in enumerate(steps):
        r, c = divmod(i, 5)
        x, y = X0 + c*(W+GAP), ys[r]
        pos.append((x, y))
    # conectores primeiro (ficam atrás dos cartões)
    for i in range(1, 10):
        (x0, y0), (x1, y1) = pos[i-1], pos[i]
        if y0 == y1:
            p = f"M{x0+W+2} {y0+86} H{x1-5}"
        else:
            p = f"M{x0+W/2} {y0+H+2} V{y0+H+22} H{x1+W/2} V{y1-6}"
        arrow(d, p, "teal", flow=False, cid=i+1, sw=2.4)
        # versão tracejada "apagada" por baixo
        d.body.insert(len(d.body)-1, f'<path d="{p}" fill="none" stroke="{T["stroke"]}" stroke-width="2" stroke-dasharray="4 6" stroke-linecap="round"/>')
    for i, (ic, t, s, ac, ch) in enumerate(steps):
        x, y = pos[i]
        node(d, x, y, W, H, ic, t, s, ac, nid=i+1, num=i+1, chip=ch)
    # legenda animada
    d.add(f'<rect x="39" y="548" width="1102" height="62" rx="14" fill="{T["panel"]}" stroke="{T["stroke"]}" stroke-width="1.4"/>')
    d.add(f'<circle class="pulse" cx="68" cy="579" r="7" fill="{T["teal"]}"/>')
    caps = [
     "Etapa 1 · O admin cadastra a conta do profissional. Ele gerencia contas, planos e acessos, mas não vê conteúdo clínico.",
     "Etapa 2 · O profissional envia o PDF do seu modelo de laudo. A importação roda na fila, nunca na requisição.",
     "Etapa 3 · A IA lê o PDF visualmente e monta o template estruturado: layout, fontes, cores, logo, tabelas e campos.",
     "Etapa 4 · O profissional marca o que é fixo e o que é variável por paciente. A IA só mexerá no variável.",
     "Etapa 5 · O profissional conecta a pasta do Google Drive, com acesso somente leitura. A leitura roda na fila.",
     "Etapa 6 · O sistema mostra quais arquivos serão usados e o profissional confirma. A IA nunca adivinha o dono de um arquivo.",
     "Etapa 7 · Nome, CPF e outros identificadores viram códigos como [PACIENTE_1] antes de qualquer envio à IA.",
     "Etapa 8 · A IA preenche apenas os campos variáveis, com a chave do próprio profissional. A geração roda na fila.",
     "Etapa 9 · O rascunho abre no editor interno. O profissional revisa, ajusta e aprova. Os códigos voltam a ser nomes.",
     "Etapa 10 · Depois da aprovação, o laudo é exportado em PDF ou Word, com o layout do modelo.",
    ]
    for i, c in enumerate(caps, 1):
        text(d, 92, 584, c, f"s cap{i}", f'style="font-size:13px;fill:{T["text"]}"')
    return d.render()
