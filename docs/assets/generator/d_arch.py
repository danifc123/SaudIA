from lib import *

MODS = {
 "identity": ("modulo-identity", "Login, JWT, 2FA", "teal"),
 "organizations": ("modulo-organizations", "Clínicas e planos", "amber"),
 "patients": ("modulo-patients", "Dados dos pacientes", "blue"),
 "integrations": ("modulo-integrations", "Drive e fontes", "teal"),
 "templates": ("modulo-templates", "Modelos de laudo", "blue"),
 "reports": ("modulo-reports", "Laudo e editor", "blue"),
 "compliance": ("modulo-compliance", "Auditoria e LGPD", "amber"),
 "shared/ai": ("modulo-shared-ai", "Interface de IA", "teal"),
}

def small(d, x, y, w, h, ic, name, sub, accent, mono=True):
    T = d.T; ac = T[accent]
    d.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{T["panel"]}" stroke="{T["stroke"]}" stroke-width="1.3"/>')
    d.add(f'<rect x="{x+10}" y="{y+(h-34)/2}" width="34" height="34" rx="10" fill="{ac}" fill-opacity="{T["tintA"]}" stroke="{ac}" stroke-opacity=".5"/>')
    ico(d, ic, x+16, y+(h-34)/2+6, 22, ac)
    text(d, x+54, y+h/2-3, name, "t mono" if mono else "t", 'style="font-size:13.5px"')
    text(d, x+54, y+h/2+14, sub, "xs")

def arquitetura(theme):
    d = Doc(1180, 760, theme, "Arquitetura: monólito modular",
            "O frontend React fala REST com um único backend FastAPI, organizado em sete módulos mais a camada shared/ai. O backend usa PostgreSQL com RLS e uma fila de tarefas em tabela, consumida por um worker. Integrations lê o Google Drive somente leitura e shared/ai fala com o provedor de IA.")
    d.css += BASE_FLOW
    T = d.T
    header(d, "ARQUITETURA · MONÓLITO MODULAR", "Um backend, módulos independentes", "Sem microserviços. Módulos conversam só por services; shared/ai isola o provedor de IA.")
    # frontend
    small(d, 60, 125, 300, 66, "web", "Frontend", "React + TypeScript", "blue", mono=False)
    arrow(d, "M210 192 V240", "blue"); text(d, 224, 222, "REST", "mono xs", 'style="font-size:11px;font-weight:700"')
    # painel do monólito
    px, py, pw, ph = 60, 242, 770, 300
    panel(d, px, py, pw, ph, "Backend FastAPI · monólito modular", T["teal"], icon="container")
    corners(d, px, py, pw, ph, T["teal"])
    order = [["identity","organizations","patients","integrations"], ["templates","reports","compliance","shared/ai"]]
    tw, th, tg = 170, 66, 14
    for r, row in enumerate(order):
        for c, m in enumerate(row):
            ic, sub, ac = MODS[m]
            x = px+24+c*(tw+tg); y = py+58+r*(th+14)
            if m == "shared/ai":
                d.add(f'<rect class="pulse" x="{x-3}" y="{y-3}" width="{tw+6}" height="{th+6}" rx="14" fill="none" stroke="{T["amber"]}" stroke-width="1.5"/>')
                ac = "amber"
            small(d, x, y, tw, th, ic, m, sub, ac)
    by = py+58+2*(th+14)
    d.add(f'<rect x="{px+24}" y="{by}" width="{4*tw+3*tg}" height="42" rx="11" fill="{T["panel2"]}" stroke="{T["stroke"]}" stroke-dasharray="5 5"/>')
    text(d, px+pw/2, by+26, "Cada módulo:  models · schemas · routers · services · repositories", "s mid mono", 'style="font-size:12px"')
    # externos
    ex = 900
    small(d, ex, 300, 230, 74, "drive-somente-leitura", "Google Drive", "somente leitura", "teal", mono=False)
    small(d, ex, 392, 230, 74, "ia", "Provedor de IA", "Claude primeiro, trocável", "amber", mono=False)
    arrow(d, f"M{px+24+3*(tw+tg)+tw+2} {py+58+th/2} H{ex-6}", "teal", dashed=True)
    arrow(d, f"M{px+24+3*(tw+tg)+tw+2} {py+58+th+14+th/2} H{ex-6}", "amber", dashed=True)
    # fundo: banco, fila, worker
    yb = 620
    small(d, 60, yb, 330, 78, "banco-de-dados", "PostgreSQL", "RLS + dados do profissional", "blue", mono=False)
    small(d, 430, yb, 330, 78, "fila-worker", "Fila de tarefas", "tabela no PostgreSQL", "blue", mono=False)
    small(d, 800, yb, 330, 78, "container", "Worker", "importa PDF, lê Drive, gera laudo", "teal", mono=False)
    arrow(d, f"M225 {py+ph+2} V{yb-6}", "blue")
    arrow(d, f"M595 {py+ph+2} V{yb-6}", "blue")
    arrow(d, f"M762 {yb+39} H794", "teal")
    arrow(d, f"M965 {yb-2} V{py+ph+30} H700 V{py+ph+4}", "teal", dashed=True)
    text(d, 975, 580, "usa os services", "xs")
    return d.render()
