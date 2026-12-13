from lib import *
from d_arch import small
from d_more import card

def pill(d, x, y, label, col):
    T = d.T; w = 12+len(label)*6.4
    d.add(f'<rect x="{x}" y="{y-12}" width="{w:.0f}" height="19" rx="6" fill="{T[col]}" fill-opacity=".18" stroke="{T[col]}" stroke-opacity=".7"/>')
    text(d, x+6, y+1.5, label, "mono", f'style="font-size:10.5px;font-weight:600;fill:{T[col]}"')
    return w

def row(d, x, y, label, token=None, col=None, plain=None):
    text(d, x, y, label, "mono xs", 'style="font-size:10.5px"')
    ox = x+len(label)*6.4+8
    if token: pill(d, ox, y, token, col)
    elif plain: text(d, ox, y, plain, "mono", f'style="font-size:10.5px;fill:{d.T["text"]}"')

# ---------------- pseudonimização ----------------
def pseudonimizacao(theme):
    D = 14
    d = Doc(1180, 550, theme, "Pseudonimização antes da IA",
            "Dados fictícios: o nome Maria Exemplo e o CPF viram códigos como [PACIENTE_1] antes de ir ao provedor de IA; a IA só vê os códigos; no retorno os códigos voltam a ser os nomes no rascunho, que o profissional revisa.")
    d.css += BASE_FLOW
    stage_css(d, 5, D, "amber")
    T = d.T
    header(d, "PSEUDONIMIZAÇÃO · DADOS FICTÍCIOS", "A IA nunca vê o nome do paciente", "Nome e CPF viram códigos antes do envio e são restaurados no rascunho.")
    W, H, GAP, X0, Y = 196, 270, 30, 40, 140
    cards = [
     ("pdf-modelo", ["Arquivos do", "paciente"], "blue", [], [("Nome", "Maria Exemplo", "amber"), ("CPF", "000.000.000-00", "amber")], [("Relato", "boa adesão")]),
     ("pseudonimizacao", ["Pseudonimização", "no sistema"], "teal", [("sistema", "teal")], [("Nome", "[PACIENTE_1]", "teal"), ("CPF", "[CPF_1]", "teal")], [("Relato", "boa adesão")]),
     ("ia", ["IA preenche", "os campos"], "amber", [("externo", "amber")], [("Recebe", "[PACIENTE_1]", "teal")], [("Escreve", "campos variáveis"), ("Nome real", "nunca vê")]),
     ("exportar", ["Restauração", "dos códigos"], "teal", [("sistema", "teal")], [("Código", "[PACIENTE_1]", "teal"), ("Volta a", "Maria Exemplo", "amber")], []),
     ("editor", ["Rascunho para", "revisão humana"], "amber", [("humano", "amber")], [("Nome", "Maria Exemplo", "amber")], [("Texto", "apresentou boa"), ("", "adesão às tarefas.")]),
    ]
    pos = [(X0+i*(W+GAP), Y) for i in range(5)]
    for i in range(1, 5):
        arrow(d, f"M{pos[i-1][0]+W+2} {Y+135} H{pos[i][0]-5}", "teal", flow=False, cid=i+1, sw=2.4)
        d.body.insert(len(d.body)-1, f'<path d="M{pos[i-1][0]+W+2} {Y+135} H{pos[i][0]-5}" stroke="{T["stroke"]}" stroke-width="2" stroke-dasharray="4 6" fill="none"/>')
    for i, (ic, t, ac, ch, toks, plains) in enumerate(cards):
        x, y = pos[i]
        node(d, x, y, W, H, ic, t, [], ac, nid=i+1, num=i+1, chip=ch)
        # painel de "documento" dentro do cartão (mesmo grupo de animação via classe)
        d.add(f'<g class="nd n{i+1}"><rect x="{x+12}" y="{y+120}" width="{W-24}" height="{H-160}" rx="10" fill="{T["bg"]}" fill-opacity=".7" stroke="{T["stroke"]}"/>')
        yy = y+142
        for (lab, tk, col) in toks:
            row(d, x+20, yy, lab, tk, col); yy += 26
        for (lab, pl) in plains:
            row(d, x+20, yy, lab, plain=pl); yy += 22
        d.add('</g>')
    # moldura da fronteira
    text(d, 40, 436, "Dados reais nunca aparecem aqui: todos os exemplos são fictícios.", "xs", 'style="font-size:11.5px"')
    d.add(f'<rect x="39" y="456" width="1102" height="64" rx="14" fill="{T["panel"]}" stroke="{T["stroke"]}" stroke-width="1.4"/>')
    d.add(f'<circle class="pulse" cx="68" cy="488" r="7" fill="{T["teal"]}"/>')
    caps = ["Etapa 1 · Os arquivos escolhidos pelo profissional contêm identificadores: nome, CPF e outros.",
            "Etapa 2 · O sistema troca cada identificador por um código, como [PACIENTE_1]. Só o necessário segue adiante.",
            "Etapa 3 · A IA, com a chave do profissional, recebe apenas os códigos e preenche os campos variáveis.",
            "Etapa 4 · De volta ao sistema, os códigos são restaurados: [PACIENTE_1] volta a ser o nome do paciente.",
            "Etapa 5 · O rascunho abre no editor. A IA gera rascunho, nunca laudo final: o profissional revisa e aprova."]
    for i, c in enumerate(caps, 1):
        text(d, 92, 493, c, f"s cap{i}", f'style="font-size:13px;fill:{T["text"]}"')
    return d.render()

# ---------------- isolamento LGPD ----------------
def isolamento(theme):
    d = Doc(1180, 790, theme, "Camadas de isolamento e barreiras de privacidade",
            "Duas camadas de isolamento: filtro pelo profissional logado na aplicação e Row-Level Security no PostgreSQL. O profissional A lê só os seus registros; o acesso aos registros de B e o acesso do admin ao conteúdo clínico são barrados. Outras barreiras: chave de IA criptografada, pseudonimização, ausência de log de conteúdo, 2FA obrigatório.")
    d.css += BASE_FLOW
    T = d.T
    header(d, "PRIVACIDADE · LGPD", "Duas camadas contra vazamento entre profissionais", "O banco recusa leitura de outro dono e a aplicação filtra pelo profissional logado.")
    # atores
    small(d, 40, 135, 230, 74, "profissional", "Profissional A", "logado, com 2FA", "blue", mono=False)
    small(d, 40, 330, 230, 74, "profissional", "Profissional B", "outro dono de registros", "teal", mono=False)
    small(d, 40, 425, 230, 74, "administrador", "Admin", "contas, planos e acessos", "amber", mono=False)
    # camadas (paredes)
    for (x, title, sub, ac, ic) in [(340, "Camada 1", "Filtro na aplicação", "blue", "cadeado-2fa"), (500, "Camada 2", "RLS no PostgreSQL", "teal", "escudo-lgpd")]:
        d.add(f'<rect x="{x}" y="120" width="120" height="400" rx="16" fill="{T[ac]}" fill-opacity=".07" stroke="{T[ac]}" stroke-width="1.6" stroke-dasharray="7 5"/>')
        ico(d, ic, x+47, 206, 26, T[ac])
        text(d, x+60, 256, title, "t mid"); text(d, x+60, 273, sub, "xs mid")
        lines(d, x+60, 296, ["só passa o que é do", "dono logado"] if ac == "blue" else ["o banco recusa", "leitura de outro", "dono"], "xs mid", 14)
    # dados
    d.add(f'<rect x="680" y="120" width="460" height="400" rx="16" fill="{T["panel"]}" stroke="{T["stroke"]}" stroke-width="1.4"/>')
    ico(d, "banco-de-dados", 702, 134, 24, T["muted"]); text(d, 734, 152, "POSTGRESQL · DADOS CLÍNICOS", "eyebrow", f'style="fill:{T["muted"]}"')
    for (y, who, ac) in [(180, "Registros de A", "blue"), (326, "Registros de B", "teal")]:
        d.add(f'<rect x="704" y="{y}" width="412" height="76" rx="12" fill="{T[ac]}" fill-opacity=".10" stroke="{T[ac]}" stroke-opacity=".6"/>')
        ico(d, "modulo-patients", 722, y+22, 30, T[ac]); text(d, 766, y+34, who, "t"); text(d, 766, y+54, "pacientes, laudos e arquivos de um único dono", "xs")
    text(d, 910, 462, "Mesmo paciente atendido por dois profissionais:", "xs mid")
    text(d, 910, 478, "registros separados e invisíveis entre si.", "xs mid")
    # setas
    arrow(d, "M274 172 H676", "blue")
    text(d, 478, 160, "lê só os seus registros", "mono xs mid", 'style="font-size:10.5px;fill:' + T["blue"] + '"')
    # A -> B bloqueado
    arrow(d, "M274 367 H330", "rose", flow=False, dashed=True, marker=False)
    d.add(f'<circle cx="400" cy="367" r="13" fill="{T["bg"]}" stroke="{T["rose"]}" stroke-width="2"/><path d="M394 361l12 12M406 361l-12 12" stroke="{T["rose"]}" stroke-width="2.2" stroke-linecap="round"/>')
    arrow(d, "M274 462 H330", "rose", flow=False, dashed=True, marker=False)
    d.add(f'<circle cx="400" cy="462" r="13" fill="{T["bg"]}" stroke="{T["rose"]}" stroke-width="2"/><path d="M394 456l12 12M406 456l-12 12" stroke="{T["rose"]}" stroke-width="2.2" stroke-linecap="round"/>')
    text(d, 40, 424, "B nunca lê registros de A", "xs", f'style="fill:{T["rose"]}"'); 
    text(d, 40, 520, "Admin sem acesso a conteúdo clínico", "xs", f'style="fill:{T["rose"]};font-weight:600"')
    # barreiras adicionais
    cw, cy = 262, 562
    items = [("chave", "Chave de IA própria", ["Criptografada no banco,", "nunca vai ao navegador", "e nunca aparece em log."], "amber"),
             ("pseudonimizacao", "Pseudonimização", ["Identificadores viram", "[PACIENTE_1] antes da IA", "e voltam no laudo."], "teal"),
             ("documento-log", "Sem log de conteúdo", ["A auditoria registra quem", "acessou o quê, nunca", "o conteúdo."], "blue"),
             ("cadeado-2fa", "Autenticação forte", ["E-mail e senha, JWT, roles", "e 2FA obrigatório", "para profissionais."], "amber")]
    for i, (ic, t, b, ac) in enumerate(items):
        x = 40+i*(cw+18)
        card(d, x, cy, cw, 124, ic, t, [], ac, mono_title=False)
        d.body.pop(0) if False else None
        lines(d, x+16, cy+72, b, "s", 15)
    d.add(f'<rect x="40" y="640" width="1100" height="0" />')
    text(d, 40, 722, "Também obrigatórios: consentimento e exportação/exclusão de dados a pedido do titular (compliance), revisão humana antes de emitir e nenhum dado real em testes.", "s", 'style="font-size:12.5px"')
    text(d, 40, 744, "Testes obrigatórios: isolamento entre profissionais (com RLS), pseudonimização antes da IA e ausência de conteúdo sensível em logs.", "s", 'style="font-size:12.5px"')
    return d.render()

# ---------------- fila ----------------
def fila(theme):
    d = Doc(1180, 600, theme, "Fila de tarefas em segundo plano",
            "A requisição REST só enfileira e responde que aceitou; a fila é uma tabela no PostgreSQL; um worker consome as tarefas de importar PDF, ler o Drive e gerar laudo, e salva o resultado no banco. Migrar para Redis só se o volume crescer.")
    d.css += BASE_FLOW
    T = d.T
    header(d, "FILA · SEGUNDO PLANO", "Tarefa pesada nunca roda na requisição", "A API responde \"aceito\"; o worker processa e o profissional acompanha o resultado.")
    y = 150
    small(d, 40, y, 180, 78, "web", "Frontend", "pede a tarefa", "blue", mono=False)
    small(d, 260, y, 190, 78, "modulo-reports", "Requisição REST", "enfileira e responde", "blue", mono=False)
    # fila
    d.add(f'<rect x="490" y="{y-30}" width="250" height="138" rx="14" fill="{T["panel"]}" stroke="{T["blue"]}" stroke-width="1.6"/>')
    ico(d, "fila-worker", 506, y-18, 24, T["blue"]); text(d, 538, y-1, "FILA · TABELA NO POSTGRESQL", "eyebrow", f'style="font-size:9.5px;fill:{T["blue"]}"')
    for i, (lab, col, st) in enumerate([("importar PDF", "blue", "em andamento"), ("ler Drive", "teal", "pendente"), ("gerar laudo", "amber", "pendente")]):
        yy = y+14+i*32
        d.add(f'<rect x="506" y="{yy}" width="218" height="26" rx="8" fill="{T[col]}" fill-opacity=".12" stroke="{T[col]}" stroke-opacity=".6"/>')
        text(d, 518, yy+17, lab, "mono", f'style="font-size:11px;font-weight:600;fill:{T[col]}"')
        text(d, 716, yy+17, st, "xs end", 'style="font-size:9.5px"')
    small(d, 790, y, 190, 78, "container", "Worker", "consome as tarefas", "teal", mono=False)
    small(d, 1020, y, 120, 78, "banco-de-dados", "Banco", "resultado", "blue", mono=False)
    arrow(d, f"M222 {y+39} H254", "blue"); arrow(d, f"M452 {y+39} H484", "blue"); arrow(d, f"M742 {y+39} H784", "teal"); arrow(d, f"M982 {y+39} H1014", "teal")
    text(d, 355, y+104, "responde: aceito", "mono xs mid", f'style="fill:{T["blue"]};font-weight:700"')
    # tipos de tarefa
    text(d, 40, 340, "O QUE RODA EM SEGUNDO PLANO", "eyebrow")
    kinds = [("pdf-modelo", "Importar o PDF do modelo", ["Lê o PDF visualmente e monta", "o template estruturado."], "blue", ("templates + shared/ai", "blue")),
             ("drive-somente-leitura", "Ler o Google Drive", ["Lista os arquivos do paciente", "(somente leitura)."], "teal", ("integrations", "teal")),
             ("ia", "Gerar o laudo", ["Preenche os campos variáveis", "e salva o rascunho."], "amber", ("reports + shared/ai", "amber"))]
    for i, (ic, t, b, ac, tg) in enumerate(kinds):
        card(d, 40+i*370, 360, 350, 134, ic, t, b, ac, tg, mono_title=False)
    d.add(f'<rect x="40" y="516" width="1100" height="50" rx="12" fill="{T["panel2"]}" stroke="{T["stroke"]}" stroke-dasharray="5 5"/>')
    ico(d, "bandeira", 56, 528, 24, T["amber"])
    text(d, 92, 546, "Hoje a fila é uma tabela no PostgreSQL com worker. Migrar para Redis só se o volume crescer.", "s", f'style="font-size:12.5px;fill:{T["text"]}"')
    return d.render()

# ---------------- desenvolvimento ----------------
def desenvolvimento(theme):
    D = 15
    d = Doc(1180, 600, theme, "Fluxo de desenvolvimento: OpenSpec, TDD e Git",
            "Cada mudança nasce no OpenSpec (proposta, specs, design e tarefas), é implementada em TDD, passa por lint, tipagem e testes, é commitada em dev com Conventional Commits em inglês e roda no CI. De dev vai para main ao fim do dia, com backup/main antes do merge e tags SemVer nos marcos.")
    d.css += BASE_FLOW
    stage_css(d, 5, D, "amber")
    T = d.T
    header(d, "FLUXO DE DESENVOLVIMENTO", "Spec primeiro, teste primeiro, nunca na main", "Cada etapa acende em ordem. O CI está escrito, mas ainda não rodou no GitHub (sem repositório remoto).")
    steps = [("pdf-modelo", ["OpenSpec"], ["Proposta, specs,", "design e tarefas"], "blue", [("spec-driven", "blue")]),
             ("teste-tdd", ["TDD"], ["Teste falha, mínimo", "para passar, refatora"], "teal", [("AAA", "teal")]),
             ("revisao-humana", ["Qualidade local"], ["make lint e make test:", "Ruff, mypy, ESLint, tsc"], "teal", [("Makefile", "teal")]),
             ("git-branch", ["Git em dev"], ["Conventional Commits", "em inglês"], "blue", [("dev", "blue")]),
             ("container", ["CI"], ["GitHub Actions: lint,", "tipagem e testes"], "amber", [("ainda sem execução", "amber")])]
    W, H, GAP, X0, Y = 190, 160, 38, 39, 140
    pos = [(X0+i*(W+GAP), Y) for i in range(5)]
    for i in range(1, 5):
        p = f"M{pos[i-1][0]+W+2} {Y+80} H{pos[i][0]-5}"
        arrow(d, p, "teal", flow=False, cid=i+1, sw=2.4)
        d.body.insert(len(d.body)-1, f'<path d="{p}" stroke="{T["stroke"]}" stroke-width="2" stroke-dasharray="4 6" fill="none"/>')
    for i, (ic, t, s, ac, ch) in enumerate(steps):
        node(d, pos[i][0], Y, W, H, ic, t, s, ac, nid=i+1, num=i+1, chip=ch)
    # faixa de git
    text(d, 40, 340, "GIT · DEV E MAIN", "eyebrow")
    d.add(f'<rect x="39" y="354" width="1102" height="192" rx="14" fill="{T["panel"]}" stroke="{T["stroke"]}" stroke-width="1.4"/>')
    ydev, ymain = 400, 490
    text(d, 60, ydev-12, "dev · desenvolvimento diário", "mono xs", f'style="fill:{T["blue"]};font-weight:700"')
    text(d, 60, ymain-12, "main · produção (nunca commitar direto)", "mono xs", f'style="fill:{T["teal"]};font-weight:700"')
    d.add(f'<path d="M60 {ydev}H1120" stroke="{T["blue"]}" stroke-width="3" stroke-linecap="round"/><path d="M60 {ymain}H1120" stroke="{T["teal"]}" stroke-width="3" stroke-linecap="round"/>')
    for x in (130, 220, 300, 390, 470, 560):
        d.add(f'<circle cx="{x}" cy="{ydev}" r="6" fill="{T["bg"]}" stroke="{T["blue"]}" stroke-width="2.5"/>')
    text(d, 345, ydev+26, "feat: · fix: · test: · refactor:", "mono xs mid", 'style="font-size:10.5px"')
    # backup + merge
    d.add(f'<path d="M640 {ymain}V{ymain+34}" stroke="{T["amber"]}" stroke-width="2" stroke-dasharray="4 4"/>')
    chip(d, 560, ymain+36, "backup/main-AAAA-MM-DD", "amber", 160)
    d.add(f'<path d="M700 {ydev}C700 {ydev+40} 780 {ymain-40} 780 {ymain}" fill="none" stroke="{T["teal"]}" stroke-width="2.5" marker-end="url(#ar-teal)"/>')
    d.add(f'<circle class="pulse" cx="740" cy="{(ydev+ymain)/2}" r="9" fill="{T["teal"]}"/>')
    text(d, 760, ydev+30, "merge ao fim do dia", "s", 'style="font-size:11.5px"')
    d.add(f'<circle cx="780" cy="{ymain}" r="7" fill="{T["teal"]}"/>')
    d.add(f'<circle cx="930" cy="{ymain}" r="6" fill="{T["amber"]}"/>')
    ico(d, "bandeira", 918, ymain-44, 24, T["amber"])
    text(d, 930, ymain+30, "tag anotada vX.Y.Z", "mono xs mid", 'style="font-size:10.5px"'); text(d, 930, ymain+45, "em marcos estáveis", "xs mid")
    text(d, 1100, ymain-12, "SemVer + push da tag", "xs end")
    return d.render()

# ---------------- roadmap ----------------
def roadmap(theme):
    d = Doc(1180, 560, theme, "Roadmap por fases",
            "Fase 0 fundação do projeto, implementada e em verificação, sem funcionalidade de negócio; fases 1 a 4 planejadas: identity; patients com RLS; shared/ai e templates; integrations e reports. Fora do MVP: chat livre sobre o paciente, painel admin avançado e vínculo de registros entre profissionais.")
    d.css += BASE_FLOW
    T = d.T
    header(d, "ROADMAP POR FASES", "Cinco fases até o primeiro laudo", "Cada fase vira uma mudança no OpenSpec. O roadmap pode ser refinado ao longo do caminho.")
    phases = [("FASE 0", "Fundação", "codigo", ["Monorepo, Docker, Makefile", "Esqueleto de backend e frontend", "CI escrito, sem execução"], "amber", ("em verificação", "amber")),
              ("FASE 1", "identity", "modulo-identity", ["Login e JWT", "2FA e roles"], "faint", ("planejado", "blue")),
              ("FASE 2", "patients + RLS", "modulo-patients", ["Pacientes por profissional", "Isolamento no banco"], "faint", ("planejado", "blue")),
              ("FASE 3", "shared/ai + templates", "modulo-templates", ["Abstração do provedor", "Importação do PDF", "Campos fixos e variáveis"], "faint", ("planejado", "blue")),
              ("FASE 4", "integrations + reports", "modulo-reports", ["Google Drive", "Geração e editor", "Revisão e exportação"], "faint", ("planejado", "blue"))]
    W, G, X0, Y = 204, 20, 40, 170
    d.add(f'<path d="M60 150H1120" stroke="{T["stroke"]}" stroke-width="3" stroke-linecap="round" stroke-dasharray="2 8"/>')
    for i, (n, t, ic, b, ac, st) in enumerate(phases):
        x = X0+i*(W+G)
        col = ac if ac != "faint" else "blue"
        if i == 0:
            d.add(f'<rect class="pulse" x="{x-3}" y="{Y-3}" width="{W+6}" height="266" rx="17" fill="none" stroke="{T["amber"]}" stroke-width="1.5"/>')
        d.add(f'<circle cx="{x+W/2}" cy="150" r="9" fill="{T["bg"]}" stroke="{T[col]}" stroke-width="3"/>' + (f'<circle cx="{x+W/2}" cy="150" r="4" fill="{T[col]}"/>' if i == 0 else ''))
        d.add(f'<rect x="{x}" y="{Y}" width="{W}" height="260" rx="14" fill="{T["panel"]}" stroke="{T[col] if i == 0 else T["stroke"]}" stroke-width="1.4"/>')
        d.add(f'<rect x="{x+14}" y="{Y+14}" width="38" height="38" rx="11" fill="{T[col]}" fill-opacity="{T["tintA"]}" stroke="{T[col]}" stroke-opacity=".5"/>')
        ico(d, ic if ic != "codigo" else "container", x+21, Y+21, 24, T[col])
        text(d, x+W-14, Y+30, n, "num end", f'style="fill:{T[col]}"')
        lines(d, x+16, Y+78, [t] if len(t) < 16 else [t.split(" + ")[0] + " +", t.split(" + ")[1]], "t", 18)
        lines(d, x+16, Y+120, b, "s", 17)
        chip(d, x+14, Y+222, st[0], st[1], w=W-28 if i == 0 else None)
    d.add(f'<rect x="40" y="456" width="1100" height="78" rx="14" fill="{T["panel2"]}" stroke="{T["stroke"]}" stroke-dasharray="5 5"/>')
    text(d, 58, 480, "FORA DO MVP · FASES FUTURAS", "eyebrow", f'style="fill:{T["muted"]}"')
    xx = 58
    for lab in ["Chat livre sobre o paciente", "Painel admin avançado", "Vínculo de registros entre profissionais (com consentimento)"]:
        xx += chip(d, xx, 494, lab, "blue")+10
    return d.render()

# ---------------- banner ----------------
def banner(theme):
    d = Doc(1180, 380, theme, "SaudIA: laudos para profissionais da saúde, com IA e revisão humana",
            "Banner conceitual: o PDF do modelo vai para a IA, que preenche só os campos variáveis, e o profissional revisa e exporta em PDF ou Word.")
    d.css += BASE_FLOW + ".ring{animation:ring 2s ease-out infinite;transform-box:fill-box;transform-origin:center}@keyframes ring{0%{opacity:.7;transform:scale(.85)}100%{opacity:0;transform:scale(1.5)}}\n"
    T = d.T
    corners(d, 14, 14, 1152, 352, T["teal"], 22, 2)
    text(d, 60, 96, "LAUDOS COM IA · REVISÃO HUMANA · LGPD", "eyebrow")
    d.add(f'<text x="56" y="178" style="font-size:78px;font-weight:800;letter-spacing:-.03em">Saud<tspan style="fill:{T["teal"]}">IA</tspan></text>')
    text(d, 60, 218, "Laudos para profissionais da saúde.", "t", 'style="font-size:20px;font-weight:600"')
    text(d, 60, 246, "A IA preenche o que varia. O profissional decide o que vale.", "s", 'style="font-size:15px"')
    x = 60
    for lab, col in [("monólito modular", "blue"), ("pt-BR", "teal"), ("privacy by design", "amber")]:
        x += chip(d, x, 282, lab, col)+10
    text(d, 60, 340, "Ilustração conceitual · Fase 0 em verificação, sem funcionalidade de negócio", "xs", 'style="font-size:11px"')
    # mini pipeline
    cy = 170
    nodes = [(690, "pdf-modelo", "modelo em PDF", "blue"), (840, "ia", "IA preenche o variável", "teal"), (990, "revisao-humana", "revisão humana", "amber"), (1115, "exportar", "PDF ou Word", "blue")]
    for i in range(3):
        a, b = nodes[i][0]+48, nodes[i+1][0]-48
        arrow(d, f"M{a} {cy} H{b}", "teal", sw=2.2)
    for (cxn, ic, lab, ac) in nodes:
        r = 36 if ic != "ia" else 42
        if ic == "ia":
            d.add(f'<circle class="ring" cx="{cxn}" cy="{cy}" r="46" fill="none" stroke="{T["teal"]}" stroke-width="2"/>')
        d.add(f'<rect x="{cxn-r}" y="{cy-r}" width="{2*r}" height="{2*r}" rx="22" fill="{T["panel"]}" stroke="{T[ac]}" stroke-width="1.8"/>')
        ico(d, ic, cxn-17, cy-17, 34, T[ac])
        if ic == "ia": chip(d, cxn-48, cy-r-40, "[PACIENTE_1]", "amber", 96)
        text(d, cxn, cy+r+24, lab, "xs mid", f'style="font-size:11.5px;fill:{T["muted"]}"')
    return d.render()
