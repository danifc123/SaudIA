import sys; sys.path.insert(0,'.')
from icons import ICONS
cells=[]
for i,(n,p) in enumerate(ICONS.items()):
    x=(i%8)*130+20; y=(i//8)*130+20
    cells.append(f'<g transform="translate({x} {y}) scale(3.4)" fill="none" stroke="#2DD4BF" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">{p}</g><text x="{x+41}" y="{y+100}" font-size="11" fill="#9db" text-anchor="middle" font-family="Segoe UI">{n}</text>')
open('sheet.html','w').write('<html><body style="margin:0;background:#0A1626"><svg xmlns="http://www.w3.org/2000/svg" width="1080" height="560">'+''.join(cells)+'</svg></body></html>')
