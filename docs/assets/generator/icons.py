# Família de ícones SaudIA: grade 24x24, traço 1.75, pontas e junções arredondadas.
ICONS = {
 "administrador": '<circle cx="12" cy="12" r="3"/><path d="M12 3.5v2.2M12 18.3v2.2M3.5 12h2.2M18.3 12h2.2M6 6l1.6 1.6M16.4 16.4L18 18M18 6l-1.6 1.6M7.6 16.4L6 18"/><circle cx="12" cy="12" r="7.5" stroke-dasharray="0.1 0.1" opacity="0"/>',
 "profissional": '<circle cx="10" cy="8" r="3.4"/><path d="M3.5 20.5c0-3.7 2.9-6 6.5-6s6.5 2.3 6.5 6"/><path d="M19 4.5v5M16.5 7h5"/>',
 "paciente": '<circle cx="12" cy="8" r="3.8"/><path d="M4.8 20.5c0-3.9 3.2-6.4 7.2-6.4s7.2 2.5 7.2 6.4"/>',
 "pdf-modelo": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h4"/>',
 "ia": '<rect x="6" y="6" width="12" height="12" rx="2.8"/><path d="M9.5 3v3M14.5 3v3M9.5 18v3M14.5 18v3M3 9.5h3M3 14.5h3M18 9.5h3M18 14.5h3"/><path d="M12 9.2l.95 1.85 1.85.95-1.85.95L12 14.8l-.95-1.85-1.85-.95 1.85-.95z"/>',
 "template-campos": '<rect x="4" y="4" width="16" height="16" rx="2.8"/><path d="M4 9.5h16M10 9.5V20"/><path d="M13.5 13.5h3.5M13.5 16.5h2"/>',
 "drive-somente-leitura": '<path d="M7.5 18.5a4.5 4.5 0 0 1-.9-8.9 6 6 0 0 1 11.2 1.5 3.8 3.8 0 0 1-.8 7.4z"/><circle cx="12.2" cy="13.6" r="1.7"/><path d="M8.6 13.6c.9-1.4 2.1-2.2 3.6-2.2s2.7.8 3.6 2.2c-.9 1.4-2.1 2.2-3.6 2.2s-2.7-.8-3.6-2.2z" opacity="0"/>',
 "pseudonimizacao": '<path d="M4 6.5c2.6 1.4 5 2 8 2s5.4-.6 8-2V12c0 4.4-3.4 7.2-8 8.5C7.4 19.2 4 16.4 4 12z"/><path d="M8.2 11.6h2.4M13.4 11.6h2.4"/><path d="M9.5 15.2c1.6 1 3.4 1 5 0"/>',
 "revisao-humana": '<circle cx="12" cy="12" r="8.5"/><path d="M8 12.4l2.7 2.7L16.2 9.4"/>',
 "exportar": '<path d="M12 4v11M7.8 11l4.2 4.2 4.2-4.2"/><path d="M5 19.5h14"/>',
 "banco-de-dados": '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/><path d="M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3"/>',
 "fila-worker": '<rect x="3" y="4" width="13" height="4" rx="1.6"/><rect x="3" y="10" width="13" height="4" rx="1.6"/><rect x="3" y="16" width="13" height="4" rx="1.6"/><path d="M18.5 9l2.8 3-2.8 3"/>',
 "escudo-lgpd": '<path d="M12 3l7.5 3v5.6c0 4.5-3.1 7.9-7.5 9.4-4.4-1.5-7.5-4.9-7.5-9.4V6z"/><path d="M8.8 12l2.3 2.3 4.2-4.4"/>',
 "cadeado-2fa": '<rect x="5" y="10.5" width="14" height="10" rx="2.6"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/><path d="M12 14.5v2.5"/>',
 "chave": '<circle cx="8" cy="15.5" r="3.8"/><path d="M10.8 12.8L20 3.6M16.5 7.1l2.9 2.9"/>',
 "olho": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
 "modulo-compliance": '<path d="M9 4h6a1 1 0 0 1 1 1v1.2H8V5a1 1 0 0 1 1-1z"/><path d="M8 5.2H6.8a1.8 1.8 0 0 0-1.8 1.8v11.2a1.8 1.8 0 0 0 1.8 1.8h10.4a1.8 1.8 0 0 0 1.8-1.8V7a1.8 1.8 0 0 0-1.8-1.8H16"/><path d="M8.8 13.2l2.2 2.2 4.2-4.4"/>',
 "modulo-identity": '<rect x="3" y="5" width="18" height="14" rx="2.8"/><circle cx="8.8" cy="11" r="2"/><path d="M5.6 16.2c.6-1.6 1.8-2.4 3.2-2.4s2.6.8 3.2 2.4"/><path d="M14.6 10h3.8M14.6 14h2.6"/>',
 "modulo-integrations": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
 "modulo-organizations": '<path d="M4.5 21V5.2A2.2 2.2 0 0 1 6.7 3h5.6a2.2 2.2 0 0 1 2.2 2.2V21"/><path d="M14.5 10.5h3a2 2 0 0 1 2 2V21M3 21h18"/><path d="M8 7.5h2.5M8 11.5h2.5M8 15.5h2.5"/>',
 "modulo-patients": '<path d="M12 20.5S4.5 16.3 4.5 10.2A4.2 4.2 0 0 1 12 7.8a4.2 4.2 0 0 1 7.5 2.4c0 6.1-7.5 10.3-7.5 10.3z"/><path d="M7.8 12h2.2l1.2-2.2 1.8 4.2 1.2-2h2"/>',
 "modulo-reports": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 17v-2.5M12 17v-5M15 17v-3.5"/>',
 "modulo-templates": '<rect x="4" y="4" width="16" height="16" rx="2.8"/><path d="M4 9.5h16M10 9.5V20"/><path d="M13.5 13.5h3.5M13.5 16.5h2"/>',
 "modulo-shared-ai": '<rect x="6" y="6" width="12" height="12" rx="2.8"/><path d="M9.5 3v3M14.5 3v3M9.5 18v3M14.5 18v3M3 9.5h3M3 14.5h3M18 9.5h3M18 14.5h3"/><path d="M12 9.2l.95 1.85 1.85.95-1.85.95L12 14.8l-.95-1.85-1.85-.95 1.85-.95z"/>',
 "teste-tdd": '<path d="M9 3h6M10 3v6.2L5.3 17.6A2 2 0 0 0 7 20.5h10a2 2 0 0 0 1.7-2.9L14 9.2V3"/><path d="M8 14.5h8"/>',
 "git-branch": '<path d="M6 3v12"/><circle cx="18" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M18 9a9 9 0 0 1-9 9"/>',
 "editor": '<path d="M4 20l1-4.2L16.3 4.5a2.1 2.1 0 0 1 3 3L8 18.8z"/><path d="M14.3 6.5l3 3"/>',
 "container": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M4 7.5l8 4.5 8-4.5M12 12v9"/>',
 "bandeira": '<path d="M5 21V4M5 4.5h11.5l-2.3 3.8 2.3 3.7H5"/>',
 "camadas": '<path d="M12 3.5l8.5 4.5-8.5 4.5L3.5 8z"/><path d="M3.5 12.2l8.5 4.5 8.5-4.5M3.5 16.4l8.5 4.5 8.5-4.5"/>',
 "bloqueio": '<circle cx="12" cy="12" r="8.5"/><path d="M6 6l12 12"/>',
 "documento-log": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M8.5 12.5l7 6M15.5 12.5l-7 6" opacity="0"/><path d="M9 14h6" /> ',
 "web": '<rect x="3" y="4.5" width="18" height="14" rx="2.6"/><path d="M3 9h18M7 6.8h.01M10 6.8h.01"/><path d="M8 21h8"/>',
}
# ajustes: administrador = engrenagem simples (limpa), nuvem sem elementos opacos
ICONS["administrador"] = '<circle cx="12" cy="12" r="3.1"/><path d="M12 3.2l1.5 2.4 2.7-.7.6 2.7 2.6 1-.9 2.6 1.6 2.3-2.2 1.8.1 2.7-2.7.4-1.2 2.5L12 19.3l-1.5 1.6-1.2-2.5-2.7-.4.1-2.7-2.2-1.8 1.6-2.3-.9-2.6 2.6-1 .6-2.7 2.7.7z" stroke-width="1.6" opacity="0"/><path d="M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M18.5 5.5l-1.7 1.7M7.2 16.8l-1.7 1.7"/><circle cx="12" cy="12" r="6.2"/>'
ICONS["administrador"] = '<circle cx="12" cy="9" r="3.4"/><path d="M5.2 20c0-3.6 3-5.8 6.8-5.8s6.8 2.2 6.8 5.8"/><path d="M8.2 3.6l1.6 1.4L12 2.6l2.2 2.4 1.6-1.4"/>'
ICONS["drive-somente-leitura"] = '<path d="M7.5 18.5a4.5 4.5 0 0 1-.9-8.9 6 6 0 0 1 11.2 1.5 3.8 3.8 0 0 1-.8 7.4z"/><circle cx="12.2" cy="14" r="1.6"/><path d="M8.7 14c.8-1.2 2-2 3.5-2s2.7.8 3.5 2c-.8 1.2-2 2-3.5 2s-2.7-.8-3.5-2z"/>'
ICONS["documento-log"] = '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M8.6 12.6l6.8 6M15.4 12.6l-6.8 6"/>'

def paths(name):
    return ICONS[name]

def icon_svg(name, color="#0F766E", size=96):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="{size}" height="{size}" '
            f'fill="none" stroke="{color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" role="img">'
            f'<title>Ícone {name}</title>{ICONS[name]}</svg>\n')
ICONS["administrador"] = '<circle cx="9.5" cy="8.5" r="3.4"/><path d="M3 20.5c0-3.7 2.8-6 6.5-6 1.3 0 2.4.3 3.4.8"/><path d="M18 11l3.2 1.2v2.7c0 2.2-1.4 3.7-3.2 4.4-1.8-.7-3.2-2.2-3.2-4.4v-2.7z"/>'
