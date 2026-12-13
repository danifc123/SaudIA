# Geradores dos assets visuais

Scripts que produziram os ícones, os diagramas SVG e os GIFs da documentação. Ficam aqui só para permitir regerar ou ajustar os assets. **Não fazem parte do produto** e não entram no CI.

> **Aviso:** foram escritos numa pasta temporária e **não foram executados novamente a partir deste local**. `gifs/frames.js` e `gifs/full.js` ainda têm caminhos absolutos da máquina de origem e precisam ser ajustados antes de rodar.

## Conteúdo

| Arquivo | Função |
|---|---|
| `lib.py` | Paleta (dark/light), helpers e blocos comuns dos SVGs |
| `icons.py` | Família de ícones (`docs/assets/icons/`) |
| `d_flow.py`, `d_arch.py`, `d_more.py`, `d_rest.py` | Diagramas SVG dark/light |
| `build.py` | Gera todos os arquivos |
| `sheet.html`, `sheet.py` | Prévia dos ícones |
| `gifs/frames.js`, `gifs/full.js` | Renderizam quadros dos SVGs animados com Playwright |
| `gifs/mkgif.py` | Monta os quadros em GIF (Pillow) |

## Requisitos

- Python 3.13 e `Pillow`
- Node e `playwright-core` (com um Chromium local)

Instale as dependências em um diretório de trabalho temporário, **nunca** de forma global e **nunca** no `package.json` ou `pyproject.toml` do projeto. Os dados dos assets são somente fictícios.
