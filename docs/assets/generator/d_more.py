from lib import *

def card(d, x, y, w, h, ic, title, body, accent="teal", tag=None, mono_title=True):
    T = d.T; ac = T[accent]
    d.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{T["panel"]}" stroke="{T["stroke"]}" stroke-width="1.4"/>')
    d.add(f'<rect x="{x+14}" y="{y+14}" width="38" height="38" rx="11" fill="{ac}" fill-opacity="{T["tintA"]}" stroke="{ac}" stroke-opacity=".5"/>')
    ico(d, ic, x+21, y+21, 24, ac)
    text(d, x+62, y+39, title, "t mono" if mono_title else "t", 'style="font-size:14.5px"')
    lines(d, x+16, y+74, body, "s", 16)
    if tag: chip(d, x+16, y+h-34, tag[0], tag[1])

# ---------------- mapa de módulos ----------------
def modulos(theme):
    d = Doc(1180, 600, theme, "Mapa de módulos e responsabilidades",
            "Oito blocos: compliance, identity, integrations, organizations, patients, reports, templates e shared/ai, cada um com sua responsabilidade. Organizations não acessa dados clínicos. Nenhum módulo chama provedor de IA diretamente.")
    d.css += BASE_FLOW
    T = d.T
    header(d, "MÓDULOS · RESPONSABILIDADES", "Sete módulos e uma camada de IA", "Ordem alfabética. Módulos só se comunicam por interfaces públicas (services).")
    data = [
     ("modulo-compliance","compliance",["Auditoria, consentimento,","exportação e exclusão","de dados (LGPD)"],"amber",("LGPD","amber")),
     ("modulo-identity","identity",["Login, JWT, 2FA e roles","(admin e profissional)"],"teal",("2FA obrigatório","teal")),
     ("modulo-integrations","integrations",["Google Drive e futuras","fontes de dados"],"teal",("somente leitura","teal")),
     ("modulo-organizations","organizations",["Clínicas, planos e contas"],"amber",("sem dados clínicos","rose")),
     ("modulo-patients","patients",["Pacientes de cada","profissional, em registros","separados e isolados"],"blue",("RLS + filtro","blue")),
     ("modulo-reports","reports",["Geração, editor, revisão","e exportação do laudo"],"blue",("revisão humana","amber")),
     ("modulo-templates","templates",["Modelos de laudo,","importação do PDF, campos","fixos e variáveis"],"blue",("vários por profissional","blue")),
     ("modulo-shared-ai","shared/ai",["Define a interface do","provedor de IA. Nenhum","módulo chama a IA direto"],"teal",("camada compartilhada","teal")),
    ]
    W, H, G = 262, 176, 18
    for i, (ic, n, b, ac, tg) in enumerate(data):
        r, c = divmod(i, 4)
        x = 36+c*(W+G); y = 128+r*(H+16)
        if n == "shared/ai":
            d.add(f'<rect class="pulse" x="{x-3}" y="{y-3}" width="{W+6}" height="{H+6}" rx="17" fill="none" stroke="{T["amber"]}" stroke-width="1.5"/>')
        card(d, x, y, W, H, ic, n, b, ac, tg)
    d.add(f'<rect x="36" y="532" width="1108" height="52" rx="12" fill="{T["panel2"]}" stroke="{T["stroke"]}" stroke-dasharray="5 5"/>')
    ico(d, "camadas", 54, 545, 26, T["teal"])
    text(d, 94, 563, "Estrutura interna igual em todos:  models · schemas · routers · services · repositories", "s mono", f'style="font-size:12.5px;fill:{T["text"]}"')
    text(d, 1126, 563, "repository isola o acesso a dados", "xs end")
    return d.render()

# ---------------- sequência de geração ----------------
def sequencia(theme):
    D = 26
    d = Doc(1180, 850, theme, "Sequência de geração do laudo com pseudonimização",
            "O profissional confirma os arquivos e pede o rascunho; reports enfileira a tarefa; o worker pseudonimiza os dados, shared/ai envia só o necessário ao provedor de IA com a chave do profissional; os identificadores são restaurados e o rascunho é salvo para revisão humana.")
    d.css += BASE_FLOW
    T = d.T
    header(d, "SEQUÊNCIA · GERAÇÃO DO LAUDO · CONCEITO", "Do pedido ao rascunho, com pseudonimização", "Ordem ilustrativa das etapas. As mensagens aparecem na sequência em que ocorrem.")
    cols = [("paciente-prof","Profissional","navegador","blue"), ("modulo-reports","reports","service","blue"), ("fila-worker","Fila","tabela PostgreSQL","blue"),
            ("container","Worker","segundo plano","teal"), ("pseudonimizacao","Pseudonimização","antes da IA","teal"), ("modulo-shared-ai","shared/ai","interface","teal"), ("ia","Provedor de IA","chave do profissional","amber")]
    X0, DX = 100, 163
    cx = [X0+i*DX for i in range(7)]
    top = 150
    for i, (ic, n, s, ac) in enumerate(cols):
        icn = "profissional" if ic == "paciente-prof" else ic
        x = cx[i]-74
        d.add(f'<rect x="{x}" y="{top}" width="148" height="56" rx="12" fill="{T["panel"]}" stroke="{T[ac]}" stroke-opacity=".7" stroke-width="1.4"/>')
        ico(d, icn, x+10, top+16, 24, T[ac])
        text(d, x+40, top+27, n, "t", 'style="font-size:12px"'); text(d, x+40, top+43, s, "xs", 'style="font-size:9.5px"')
        d.add(f'<path d="M{cx[i]} {top+58}V{top+640}" stroke="{T["stroke"]}" stroke-width="1.4" stroke-dasharray="3 6"/>')
    msgs = [
     (0,1,"confirma arquivos e pede rascunho","blue",False), (1,2,"enfileira a geração","blue",False), (1,0,"aceito · roda em segundo plano","faint",True),
     (2,3,"entrega a tarefa","blue",False), (3,4,"dados + campos variáveis","teal",False), (4,3,"texto com [PACIENTE_1]","teal",True),
     (3,5,"pede o preenchimento","teal",False), (5,6,"só o necessário, pseudonimizado","amber",False), (6,5,"campos preenchidos","amber",True),
     (5,3,"resultado","teal",True), (3,4,"restaura os identificadores","teal",False), (3,1,"salva o rascunho","blue",False), (0,1,"revisa, aprova e exporta PDF ou Word","blue",False),
    ]
    n = len(msgs); p = 100.0/(n+1)
    y0, dy = top+96, 42
    for i, (a, b, lab, col, ret) in enumerate(msgs, 1):
        y = y0+(i-1)*dy
        xa, xb = cx[a], cx[b]; s = 1 if xb > xa else -1
        xs, xe = xa+s*5, xb-s*7
        st, en = (i-1)*p, i*p
        d.keyframes.append(f"@keyframes sq{i}{{0%,{max(st-.01,0):.2f}%{{opacity:.0}}{st:.2f}%{{opacity:1}}{(n+.6)*p:.2f}%{{opacity:1}}{(n+.95)*p:.2f}%,100%{{opacity:0}}}}")
        d.css += f".sq{i}{{animation:sq{i} {D}s linear infinite;opacity:0}}\n"
        dash = ' stroke-dasharray="6 5"' if ret else ''
        mid = (xs+xe)/2
        d.add(f'<g class="sq{i}"><path d="M{xs} {y}H{xe}" stroke="{T[col]}" stroke-width="2" fill="none" stroke-linecap="round" marker-end="url(#ar-{col})"{dash}/>'
              f'<circle cx="{xa}" cy="{y}" r="4.5" fill="{T[col]}"/>'
              f'<text x="{mid}" y="{y-8}" class="mid" style="font-size:11.5px;font-weight:600;fill:{T["text"]}">{esc(lab)}</text>'
              f'<text x="{min(xa,xb)-0}" y="{y+16}" class="num" style="display:none">{i}</text></g>')
    chip_w = 14+len("o provedor só recebe texto pseudonimizado")*6.3
    d.add(f'<rect x="{cx[3]-60}" y="{y0+n*dy-8}" width="{DX*3+120}" height="34" rx="12" fill="{T["amber"]}" fill-opacity=".12" stroke="{T["amber"]}" stroke-opacity=".6"/>')
    ico(d, "pseudonimizacao", cx[3]-48, y0+n*dy-4, 24, T["amber"])
    text(d, cx[3]-14, y0+n*dy+14, "O provedor de IA só recebe texto pseudonimizado, sem nome real.", "s", f'style="font-size:12.5px;fill:{T["text"]}"')
    return d.render()
