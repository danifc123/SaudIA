# Design system da documentação visual

Guia mínimo dos assets do README do SaudIA. Todos os SVGs são **autocontidos** (sem script, sem fonte externa, sem imagem remota), com `<title>` e `<desc>`.

## Paleta

Tema escuro e claro com a mesma lógica: azul profundo (estrutura), teal (confiança, fluxo ativo) e âmbar (atenção humana: revisão, status, alertas). Rosa só para "bloqueado".

| Papel | Escuro | Claro |
|---|---|---|
| Fundo | `#0A1626` | `#F6F9FC` |
| Painel | `#102A43` | `#FFFFFF` |
| Painel 2 | `#163754` | `#EDF3F9` |
| Contorno | `#27496B` | `#C3D3E2` |
| Texto | `#EAF3FA` | `#0B2A3C` |
| Texto secundário | `#9BB3C7` | `#4A6176` |
| Azul | `#5B9DFF` | `#1D4ED8` |
| Teal | `#2DD4BF` | `#0F766E` |
| Âmbar | `#FBBF24` | `#B45309` |
| Bloqueio | `#FB7185` | `#BE123C` |

Cada diagrama existe em `-dark.svg` e `-light.svg` e entra no Markdown com `<picture>` (`prefers-color-scheme`). Os GIFs usam o tema escuro.

## Tipografia

Somente pilhas do sistema, para funcionar no GitHub sem baixar fonte:

- Texto: `system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif`
- Código e rótulos: `ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace`
- Escala: título 30 px/700, título de cartão 14,5 px/650, texto 12 px, legenda 10,5 px, rótulo em caixa alta com espaçamento 0,22 em.

## Ícones

Pasta [`icons/`](icons): 33 ícones, um por conceito. Grade **24x24**, traço **1,75**, pontas e junções arredondadas, sem preenchimento. Prévia: [`icones-dark.svg`](icones-dark.svg) e [`icones-light.svg`](icones-light.svg).

## Forma e movimento

- Cantos: cartões 14 px, tiles de ícone 11 px, chips 11 px (pílula), quadro 20 px.
- Sombras: nenhuma. A profundidade vem de contorno de 1,4 px e de tint de 10 a 16% na cor de acento.
- Animação leve em CSS dentro do SVG: pontos que percorrem as setas, pulso em nós ativos e etapas que acendem em sequência (ciclo único, reinicia sozinho). Respeita `prefers-reduced-motion` nos efeitos contínuos.
- GIFs (`gifs/`) são quadros do próprio SVG animado, renderizados com Playwright e montados com paleta global, laço infinito e dados **fictícios**.
