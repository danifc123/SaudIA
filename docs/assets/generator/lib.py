import html
from icons import ICONS

SANS = "system-ui,-apple-system,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"

THEMES = {
 "dark": dict(bg="#0A1626", bg2="#0E2036", panel="#102A43", panel2="#163754", stroke="#27496B",
              text="#EAF3FA", muted="#9BB3C7", faint="#5E7C96", blue="#5B9DFF", teal="#2DD4BF",
              amber="#FBBF24", rose="#FB7185", tintA=0.16, dots="#1B3550"),
 "light": dict(bg="#F6F9FC", bg2="#EAF1F7", panel="#FFFFFF", panel2="#EDF3F9", stroke="#C3D3E2",
               text="#0B2A3C", muted="#4A6176", faint="#8AA0B3", blue="#1D4ED8", teal="#0F766E",
               amber="#B45309", rose="#BE123C", tintA=0.10, dots="#D5E1EC"),
}

def esc(s): return html.escape(s, quote=False)

class Doc:
    """Monta um SVG autocontido (sem scripts, sem fontes externas) para um tema."""
    def __init__(self, w, h, theme, title, desc, css=""):
        self.w, self.h, self.T, self.name = w, h, THEMES[theme], theme
        self.title, self.desc, self.css = title, desc, css
        self.body = []
        self.keyframes = []
    def add(self, s): self.body.append(s)
    def render(self):
        T = self.T
        css = f"""
text{{font-family:{SANS};fill:{T['text']}}}
.mono{{font-family:{MONO}}}
.h1{{font-size:30px;font-weight:700;letter-spacing:-.01em}}
.h2{{font-size:15.5px;font-weight:650}}
.t{{font-size:14.5px;font-weight:650}}
.s{{font-size:12px;fill:{T['muted']}}}
.xs{{font-size:10.5px;fill:{T['muted']}}}
.eyebrow{{font-family:{MONO};font-size:11px;letter-spacing:.22em;fill:{T['teal']};font-weight:600}}
.num{{font-family:{MONO};font-size:11px;font-weight:700;fill:{T['faint']}}}
.mid{{text-anchor:middle}}
.end{{text-anchor:end}}
.bold{{font-weight:700}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.nd{{opacity:1!important}}[class~="mid"][class*="cap"],[class*=" cap"]{{opacity:0}}[class^="sq"]{{opacity:1}}}}
"""+self.css+"\n"+"\n".join(self.keyframes)
        markers = "".join(
            f'<marker id="ar-{k}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M1 1.5L8.5 5L1 8.5z" fill="{T[k]}"/></marker>' for k in ("blue","teal","amber","muted","rose","faint"))
        defs = (f'<defs>{markers}'
                f'<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1.1" fill="{T["dots"]}"/></pattern>'
                f'<linearGradient id="gbg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{T["bg"]}"/><stop offset="1" stop-color="{T["bg2"]}"/></linearGradient>'
                f'</defs>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" role="img" aria-labelledby="t d">\n'
                f'<title id="t">{esc(self.title)}</title><desc id="d">{esc(self.desc)}</desc>\n'
                f'<style>{css}</style>{defs}\n'
                f'<rect width="{self.w}" height="{self.h}" rx="20" fill="url(#gbg)"/>'
                f'<rect width="{self.w}" height="{self.h}" rx="20" fill="url(#dots)" opacity=".7"/>'
                f'<rect x=".75" y=".75" width="{self.w-1.5}" height="{self.h-1.5}" rx="19.5" fill="none" stroke="{T["stroke"]}" stroke-width="1.5"/>\n'
                + "\n".join(self.body) + "\n</svg>\n")

# ---------- primitivas ----------
def ico(d, name, x, y, size, color):
    s = size/24
    d.add(f'<g transform="translate({x} {y}) scale({s:.3f})" fill="none" stroke="{color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')

def text(d, x, y, s, cls="s", extra=""):
    d.add(f'<text x="{x}" y="{y}" class="{cls}" {extra}>{esc(s)}</text>')

def lines(d, x, y, arr, cls="s", lh=16, extra=""):
    for i, l in enumerate(arr):
        text(d, x, y+i*lh, l, cls, extra)

def header(d, eyebrow, title, sub=None, x=40, y=50):
    text(d, x, y, eyebrow, "eyebrow")
    text(d, x, y+34, title, "h1")
    if sub: text(d, x, y+58, sub, "s", 'style="font-size:13.5px"')

def corners(d, x, y, w, h, color, L=14, sw=2):
    d.add(f'<path d="M{x} {y+L}V{y}H{x+L} M{x+w-L} {y}H{x+w}V{y+L} M{x+w} {y+h-L}V{y+h}H{x+w-L} M{x+L} {y+h}H{x}V{y+h-L}" '
          f'fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" opacity=".9"/>')

def panel(d, x, y, w, h, title=None, color=None, dashed=False, r=16, fill=None, icon=None):
    T = d.T; color = color or T["stroke"]
    dash = ' stroke-dasharray="6 5"' if dashed else ''
    d.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill or T["bg"]}" fill-opacity="{0.55 if not fill else 1}" stroke="{color}" stroke-width="1.4"{dash}/>')
    if title:
        tx = x+18
        if icon: ico(d, icon, x+16, y+12, 22, color if color != T["stroke"] else T["muted"]); tx = x+46
        text(d, tx, y+29, title.upper(), "eyebrow", f'style="fill:{color if color != T["stroke"] else T["muted"]};letter-spacing:.16em"')

def node(d, x, y, w, h, ic, title, sub=(), accent="teal", nid=None, num=None, chip=None, big=False):
    """Cartão com tile de ícone, título e legenda. nid liga o cartão a animações (class n{nid})."""
    T = d.T; ac = T[accent]
    cls = f' class="nd n{nid}"' if nid is not None else ''
    g = [f'<g{cls}>']
    g.append(f'<rect class="box" x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{T["panel"]}" stroke="{T["stroke"]}" stroke-width="1.4"/>')
    g.append(f'<rect class="tile" x="{x+14}" y="{y+14}" width="40" height="40" rx="11" fill="{ac}" fill-opacity="{T["tintA"]}" stroke="{ac}" stroke-opacity=".5" stroke-width="1"/>')
    d.add("".join(g))
    ico(d, ic, x+22, y+22, 24, ac)
    if num is not None: text(d, x+w-14, y+28, f"{num:02d}", "num end")
    ty = y+76
    tl = title if isinstance(title, (list, tuple)) else [title]
    for i, l in enumerate(tl): text(d, x+16, ty+i*18, l, "t")
    sy = ty+len(tl)*18-2
    lines(d, x+16, sy, sub, "s", 15)
    if chip:
        cx = x+16; cy = y+h-30
        for (label, col) in chip:
            wv = 8+len(label)*6.4
            d.add(f'<rect x="{cx}" y="{cy}" width="{wv:.0f}" height="20" rx="10" fill="{T[col]}" fill-opacity=".14" stroke="{T[col]}" stroke-opacity=".6"/>')
            text(d, cx+wv/2, cy+14, label, "mono mid", f'style="font-size:10px;font-weight:600;fill:{T[col]}"')
            cx += wv+6
    d.add('</g>')

def chip(d, x, y, label, col="teal", w=None):
    T = d.T; wv = w or 14+len(label)*6.3
    d.add(f'<rect x="{x}" y="{y}" width="{wv:.0f}" height="22" rx="11" fill="{T[col]}" fill-opacity=".14" stroke="{T[col]}" stroke-opacity=".6"/>')
    text(d, x+wv/2, y+15, label, "mono mid", f'style="font-size:10.5px;font-weight:600;fill:{T[col]}"')
    return wv

def arrow(d, path, color="teal", flow=True, dashed=False, cid=None, marker=True, sw=2):
    T = d.T
    dash = ' stroke-dasharray="6 6"' if dashed else ''
    m = f' marker-end="url(#ar-{color})"' if marker else ''
    cls = f' class="cn c{cid}"' if cid is not None else ''
    d.add(f'<path{cls} d="{path}" pathLength="100" fill="none" stroke="{T[color]}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"{dash}{m} opacity=".85"/>')
    if flow and cid is None:
        d.add(f'<path class="flow" d="{path}" fill="none" stroke="{T[color]}" stroke-width="{sw+1.5}" stroke-linecap="round" stroke-dasharray="1.2 24" pathLength="100"/>')

def stage_css(d, n, D, lit_col, mode="progressive"):
    """Gera keyframes por etapa: apagado -> aceso no seu intervalo -> 'feito' até o fim do ciclo."""
    T = d.T; p = 100.0/ (n+1)  # reserva 1 fatia de pausa no fim
    d.css += f"""
.nd .box{{transition:none}}
"""
    for i in range(1, n+1):
        a, b = (i-1)*p, i*p
        e = min(a+p*0.18, b)
        d.keyframes.append(f"""
@keyframes nd{i}{{0%,{max(a-0.01,0):.2f}%{{opacity:.38}}{a:.2f}%{{opacity:1}}{(n+0.55)*p:.2f}%{{opacity:1}}{(n+0.9)*p:.2f}%,100%{{opacity:.38}}}}
@keyframes bx{i}{{0%,{max(a-0.01,0):.2f}%{{stroke:{T['stroke']};stroke-width:1.4}}{a:.2f}%,{b:.2f}%{{stroke:{T[lit_col]};stroke-width:2.6}}{min(b+0.4,100):.2f}%,{(n+0.55)*p:.2f}%{{stroke:{T['teal']};stroke-width:1.4}}{(n+0.9)*p:.2f}%,100%{{stroke:{T['stroke']};stroke-width:1.4}}}}
@keyframes cn{i}{{0%,{max(a-0.01,0):.2f}%{{stroke-dashoffset:100;opacity:.25}}{a:.2f}%{{stroke-dashoffset:100;opacity:.9}}{e:.2f}%{{stroke-dashoffset:0}}{(n+0.55)*p:.2f}%{{stroke-dashoffset:0;opacity:.9}}{(n+0.9)*p:.2f}%,100%{{stroke-dashoffset:100;opacity:.25}}}}
@keyframes cp{i}{{0%,{max(a-0.01,0):.2f}%{{opacity:0}}{a+0.9:.2f}%,{b-0.9:.2f}%{{opacity:1}}{b:.2f}%,100%{{opacity:0}}}}
""")
        d.css += f".n{i}{{animation:nd{i} {D}s linear infinite}}.n{i} .box{{animation:bx{i} {D}s linear infinite}}.c{i}{{stroke-dasharray:100;animation:cn{i} {D}s linear infinite}}.cap{i}{{animation:cp{i} {D}s linear infinite;opacity:0}}\n"

BASE_FLOW = """
.flow{animation:dash 2s linear infinite}
@keyframes dash{from{stroke-dashoffset:25.2}to{stroke-dashoffset:0}}
@keyframes pulse{0%,100%{opacity:.35;transform:scale(1)}50%{opacity:.9;transform:scale(1.08)}}
.pulse{animation:pulse 2s ease-in-out infinite;transform-box:fill-box;transform-origin:center}
@media (prefers-reduced-motion:reduce){.flow,.pulse{animation:none}}
"""
