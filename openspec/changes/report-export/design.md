# Design

## Context

- O laudo guarda, cifrado, o `ReportContent` (cópia da estrutura v2 + `values` + trilha de arquivos) e, em `report_assets`, as imagens da estrutura copiadas na criação. Só o estado "aprovado" libera a exportação; editar um aprovado o devolve a rascunho (`report-review`). Motivação e escopo estão em `proposal.md`; os requisitos, na spec.
- Nada no código troca `{{campo}}` pelo valor: a estrutura só **guarda** os marcadores (validados contra `fields`, mais `{{pagina}}` e `{{total_paginas}}` no cabeçalho e no rodapé). Esta mudança cria essa substituição.
- O `reports` já importa `TemplateStructure` do `templates` (schema público); o exportador só o lê. Nenhum acesso a tabela ou repository de outro módulo.
- `pillow` e `pypdfium2` já são dependências; `reportlab` e `python-docx` não são. O `Dockerfile` copia o código e roda `pip install .`.

## Goals / Non-Goals

**Goals:**
- Um PDF fiel ao design do modelo e um Word editável, ambos gerados na hora a partir da mesma estrutura, sem estado novo no banco.
- Entrega protegida: dono apenas, sem cache, sem conteúdo em log, sem nome de paciente no nome do arquivo.

**Non-Goals:**
- Layout idêntico ao PDF dentro do Word; guardar o arquivo; tela de exportação; PDF/A, assinatura, marca d'água.

## Decisions

**1. Cada formato traduz a estrutura pelos recursos nativos dele (opção B).** O PDF usa o Platypus do reportlab e o Word usa as estruturas do python-docx. Alternativa descartada: um modelo de desenho comum com dois "desenhistas" (o Word viraria um desenho preso, sem edição, que é o motivo de existir o Word). O que é comum fica pequeno e testável: a **substituição de texto** (decisão 3) e o **mapeamento de fontes** (decisão 5).

**2. Onde mora o código (módulo `reports`, pastas planas como o resto do projeto).**
- `services/export_service.py`: `ReportExportService` valida estado e dono, carrega o conteúdo e as imagens e chama o renderizador do formato.
- `services/export_text.py`: substituição de marcadores (decisão 3), função pura.
- `services/export_fonts.py`: mapeamento e registro das fontes (decisão 5).
- `services/pdf_renderer.py` e `services/docx_renderer.py`: funções puras `render_pdf(structure, values, images) -> bytes` e `render_docx(...) -> bytes`, sem banco nem rede.
- `routers/report_export.py`: a rota. Ela **reutiliza** `get_report_service` (e a mesma varredura de rotas de `test_role_access.py`), então o profissional é ligado ao banco (RLS) antes de qualquer leitura.
- O service obtém o laudo por `ReportService.get_with_content` e as imagens por `ReportAssetRepository` (mesmo módulo), decifrando com `decrypt_bytes`. Nenhuma tabela nova, nenhuma migração.

**3. Substituição de marcadores.** `{{id}}` vira: `field.value` para campo fixo; `values[id]` para variável (vazio se `None`); texto cru nunca é reinterpretado (uma passada, sem recursão, então um valor que contenha `{{outro}}` não é expandido). Em cabeçalho e rodapé, `{{pagina}}` e `{{total_paginas}}` são deixados para o formato resolver (reportlab: número conhecido no desenho; Word: campo `PAGE`/`NUMPAGES`). Quebras de linha do valor viram quebra de linha do formato.

**4. Texto de valor nunca é marcação.** O Platypus interpreta um mini-HTML em `Paragraph` (`<b>`, `<font>`, `<img src=...>`, que pode ler arquivo ou URL). Os valores vêm da IA e do profissional, então todo texto é escapado (`&`, `<`, `>`) antes de entrar em `Paragraph`, e só o renderizador injeta as tags dele (negrito, cor, `<br/>`). Há teste com um valor `<img src="…">` e `<font>` que deve sair como texto literal. No Word o texto vai por `add_run(text)`, que não interpreta marcação.

**5. Fontes.** Arquivos livres no repositório, em `backend/app/assets/fonts/`: Carlito (Regular, Bold, Italic, BoldItalic) e Liberation Sans, Serif e Mono (4 variantes cada), com os textos de licença (SIL OFL 1.1) e um `FONTS.md` com origem e SHA-256 de cada arquivo. Mapa em minúsculas e sem espaços extras: `calibri`/`carlito` → Carlito; `arial`/`helvetica`/`liberation sans` → Liberation Sans; `times new roman`/`times`/`georgia` → Liberation Serif; `courier new`/`courier` → Liberation Mono; **padrão: Carlito**. Alternativa descartada: ler fontes do sistema (varia por máquina e por licença) e as 14 fontes padrão do PDF (sem acentos completos e sem métrica igual à do Word). O reportlab registra `TTFont` por família (`registerFontFamily`) uma vez, de forma preguiçosa; ele embute só o subconjunto usado. **No Word**, o `.docx` guarda o nome da fonte, não o arquivo: o nome do modelo é gravado **como está** (a máquina da profissional tem Calibri ou Arial), e só o PDF usa o mapa. Se o nome for desconhecido, o Word faz a substituição dele.

**6. PDF (Platypus).**
- `BaseDocTemplate` com tamanho (`A4` ou `Letter`), orientação e margens do modelo, e dois `PageTemplate`: um para a primeira página e outro para as demais, para o cabeçalho "só na primeira".
- Cabeçalho e rodapé são listas de blocos de fluxo. Cada um é medido (`wrap`) na largura útil e o `Frame` do corpo é encolhido por essa altura; o desenho acontece no `onPage`.
- **Total de páginas em duas passadas:** a primeira monta o documento só para contar as páginas; a segunda monta de verdade com `total_paginas` conhecido. Alternativa descartada: canvas que adia o desenho para o fim (não casa com cabeçalho feito de blocos medidos). O custo é dobrar o tempo de montagem, aceitável porque o laudo tem poucas páginas.
- Mapeamento dos blocos: título e texto → `Paragraph` (estilo da fonte nomeada do bloco; sem `font`, Carlito 11 pt preto; títulos: 16, 13 e 11 pt em negrito para os níveis 1 a 3); tabela → `Table` com `TableStyle` (fundo e fonte do cabeçalho, grade, listras, pesos de largura, alinhamento por coluna); divisória → `HRFlowable`; imagem → `Image` do cache de bytes no tamanho do bloco, ou `Spacer` quando ausente; `row` → `Table` sem grade com uma célula por `Cell`, larguras proporcionais aos pesos e `valign`.
- Fundo, borda e preenchimento de bloco: o `Paragraph` não aceita borda por lado, então o bloco que declara algum deles é embrulhado numa `Table` de uma célula (`BACKGROUND`, `LINEABOVE`/`LINEBELOW`/`LINEBEFORE`/`LINEAFTER`, `*PADDING`). Espaçamento antes e depois vira `Spacer`.
- Tabelas longas quebram entre páginas (`repeatRows=1` repete o cabeçalho). Linha de células e bloco com borda ficam inteiros quando cabem (`KeepTogether`).

**7. Word (python-docx).**
- `Document()` com seção configurada (tamanho, orientação, margens). Texto em `Paragraph`/`Run` com fonte, tamanho, negrito, itálico, cor e alinhamento do modelo.
- Cabeçalho e rodapé nas seções `header` e `footer` do documento; "só na primeira página" usa `different_first_page_header_footer` (o cabeçalho vai em `first_page_header`, o `header` comum fica vazio; o rodapé vai nos dois).
- Número de página: o python-docx não tem API para campos, então o renderizador insere campos `PAGE` e `NUMPAGES` com `w:fldSimple` em XML (`OxmlElement`).
- Fundo, borda e preenchimento: `w:shd` e `w:pBdr` no parágrafo, ou `w:tcPr` (`w:shd`, `w:tcBorders`, margens) na célula quando o bloco está dentro de uma tabela. Tabela → tabela do Word com larguras pelos pesos; `row` → tabela sem grade; divisória → parágrafo com borda inferior; imagem → `add_picture` no tamanho do bloco; ausente → parágrafo vazio com a altura do bloco.
- A quebra de página fica com o Word. O Word **não** é testado contra o PDF página a página (ver riscos).

**8. Imagens.** O service decifra só as imagens citadas por `asset_id` na estrutura, uma vez cada, e passa um `dict[UUID, bytes]` aos renderizadores. Imagem sem arquivo, ou cujo `asset_id` não tem cópia (laudo anterior à `template-fidelity`), vira espaço em branco de mesmo tamanho; nunca é erro. As imagens já foram recodificadas e limitadas (2 MB, 4000 px) no envio, então a renderização não revalida.

**9. Rota e entrega.** `GET /api/v1/reports/{report_id}/export?format=pdf|docx` com `format` como `Literal["pdf", "docx"]` obrigatório (validação do FastAPI devolve 422). Ordem de erros: 404 (inexistente ou alheio, igual) → 409 (não aprovado, ou conteúdo ilegível) → 200. Resposta: `Response(content=bytes)` com `media_type`, `Content-Disposition: attachment; filename="laudo-<8 primeiros caracteres do id>.<ext>"` (nome neutro; o id não é dado clínico), `Cache-Control: no-store` e `X-Content-Type-Options: nosniff`. A rota é síncrona (`def`), então roda no pool de threads do FastAPI e não trava o laço de eventos. Fica na requisição, sem fila: o trabalho é de segundos (no máximo 200 blocos e 10 imagens de 2 MB), e o AGENTS pede a fila para tarefa pesada de verdade (importar PDF, ler o Drive, gerar com IA). Se o PDF passar a demorar de verdade, migra-se para a fila sem mudar a spec de conteúdo.

**10. Logs.** Logger `saudia.reports`, `event=report_exported report=<id> format=<pdf|docx> code=-`; e `event=report_export_refused report=<id> code=<not_approved|unreadable>`. Nunca texto, valores, nomes, bytes de imagem nem tamanho do arquivo.

**11. Dependências e empacotamento.** `reportlab>=4,<5` e `python-docx>=1,<2` em `pyproject.toml`. O `pip install .` do Docker não copia arquivos que não sejam código, então as fontes entram por `[tool.setuptools.package-data]` e o caminho é resolvido a partir de `__file__` do módulo de fontes (e, como o `uvicorn` roda de `/srv`, o código-fonte copiado também está lá). Há teste que falha se a pasta de fontes não estiver onde o módulo procura.

**12. Testes.** Dados e imagens só fictícios; sem IA, sem rede. Unitários puros: substituição de marcadores (fixo, variável, em branco, valor com `{{outro}}`, quebras de linha), escape de marcação, mapeamento de fontes e a regra do padrão. Unitários dos renderizadores com estruturas montadas à mão: o PDF é lido com `pypdfium2` (número e tamanho das páginas, texto de cada página, cabeçalho "só na primeira", "Página 1 de 2") e as fontes embutidas são conferidas no `/BaseFont` com prefixo de subconjunto; o Word é reaberto com `python-docx` (texto dos parágrafos e das células, texto do cabeçalho e do rodapé nas seções, `w:fldSimple` PAGE e NUMPAGES, tabelas e imagem). Integração com PostgreSQL real: 200 em PDF e Word para aprovado; 409 em rascunho, gerando, falho e aprovado-depois-editado; 404 idêntico para laudo alheio; 403 do admin; 422 de formato; cabeçalhos da resposta; imagem copiada aparece e imagem ausente não falha; nenhuma linha nova nas tabelas; `caplog` sem os valores fictícios nem bytes. A varredura de rotas de `test_role_access.py` passa a cobrir a rota nova.

## Risks / Trade-offs

- [O Word quebra a página diferente do PDF e pode ficar um pouco diferente] → é o preço de um Word editável; o PDF é o critério de fidelidade e isso fica dito na proposta. Reforçar o Word com tabelas de largura fixa e fontes pelo nome do modelo reduz a diferença.
- [A profissional não tem a fonte do modelo no Word] → o Word substitui; o PDF não é afetado, pois embute a fonte livre equivalente.
- [Fonte livre tem métrica "equivalente" e não idêntica à original] → Carlito e Liberation foram desenhadas para ter a mesma largura de Calibri, Arial e Times; o texto quebra nos mesmos pontos na prática.
- [Texto de valor injeta marcação no PDF] → escape obrigatório e teste dedicado (decisão 4).
- [Estrutura grande deixa a exportação lenta e ocupa uma thread] → limites já existentes (200 blocos, 10 imagens de 2 MB) e duas passadas só de contagem; se virar problema real, vai para a fila.
- [Imagem de laudo antigo ausente] → vira espaço em branco, sem erro; a profissional vê o espaço e reabre o modelo, se quiser.
- [Licença e origem das fontes] → só OFL, com texto de licença e SHA-256 no repositório; o arquivo vem do lançamento oficial do projeto da fonte.
- [Dois pacotes novos entram no CI de varredura de dependências] → versões com teto de série maior, como o resto do `pyproject.toml`.

## Migration Plan

Sem migração de banco. Passos: instalar as duas dependências no ambiente e na imagem Docker, incluir a pasta de fontes e subir o backend; o worker não precisa mudar. Rollback: remover a rota; nenhum dado novo existe.

## Open Questions

- Vale um carimbo discreto de "gerado em" no rodapé do arquivo? Fica para depois: mudaria só o conteúdo exportado, não esta spec.
- O Word deve trazer a fonte do modelo como "fonte preferida" mesmo sem a profissional tê-la? É decisão de uma evolução (fonte embutida no `.docx`), sem mudar estas specs.
