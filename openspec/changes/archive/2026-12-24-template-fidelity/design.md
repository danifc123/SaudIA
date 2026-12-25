# Design

## Context

- Hoje o modelo é um JSON `TemplateStructure` (`schema_version: Literal[1]`, `extra="forbid"`) guardado em `templates.content` (JSONB), com o PDF original cifrado em `original_encrypted` (que o profissional pode apagar). O bloco de imagem só tem `role`, largura e altura; o arquivo do logo não existe em lugar nenhum. O laudo copia a estrutura na criação e a guarda cifrada.
- A importação (`template.import`) renderiza as páginas, pede a estrutura à IA do profissional e grava em "revisão". A edição (`PATCH`) valida a estrutura inteira e devolve o modelo para revisão.
- Regras que moldam tudo (AGENTS §3, §4): módulos só conversam por services públicos; sem conteúdo em log; dado cifrado em repouso; isolamento por RLS mais filtro de dono; tarefa pesada na fila. Motivação e escopo estão em `proposal.md`; os requisitos, nas specs.

## Goals / Non-Goals

**Goals:**
- Um formato v2 que descreva o visual do modelo com fidelidade suficiente para o exportador reproduzi-lo, sem quebrar nada gravado em v1.
- O logo entrar no sistema por dois caminhos (extração automática e envio manual), sempre cifrado e isolado, e acompanhar o laudo.

**Non-Goals:**
- Desenhar PDF ou Word (fase `report-export`), validar a qualidade visual do que a IA devolve (depende de chave de IA real, ainda inexistente), vetores, listas, formatação dentro do parágrafo.

## Decisions

**1. Estrutura v2 aditiva, no mesmo modelo.** `schema_version: Literal[1, 2]`. Todas as propriedades novas são opcionais e `None` significa "padrão do renderizador", então um documento v1 valida sem mudança e nada é migrado no banco. Os campos novos são aceitos também em documentos marcados como v1 (sem trava por versão): a versão informa o que a IA foi instruída a produzir, não restringe o que o validador entende. Alternativa descartada: modelos Pydantic separados para v1 e v2 com conversor (duplica o validador e cria um passo de migração sem ganho).

**2. Forma do v2.** Todas as medidas em mm (blocos) ou pt (espessura de linha); cores `#RRGGBB`.
- `Border {color, width_pt 0.25..6, sides}` (lados `top|right|bottom|left`, padrão os quatro).
- Em todo bloco: `space_before_mm`, `space_after_mm` (0..50), `background`, `border`, `padding_mm` (0..30).
- `TableBlock`: `header_fill`, `header_font` (precisa existir em `styles.fonts`), `grid: Border`, `stripe_fill`, `column_weights` (inteiros 1..20) e `column_align`, ambos com uma entrada por coluna.
- `DividerBlock`: `color`, `thickness_pt`. `ImageBlock`: `asset_id: UUID | None`.
- `Page`: `header` e `footer` (listas de blocos de fluxo) e `header_pages: all|first`.
- `RowBlock {type: "row", cells[2..3]}`; `Cell {weight 1..10, valign, blocks[1..10]}` com blocos título, texto, imagem ou divisória (sem tabela nem linha: o aninhamento fica com um nível, o que mantém o validador e o exportador simples).
- Dois conjuntos de blocos: `FlowBlock` (título, texto, imagem, divisória, linha) vale para cabeçalho, rodapé e células; o corpo usa `FlowBlock` mais a tabela.
- Marcadores `{{pagina}}` e `{{total_paginas}}` valem só no cabeçalho e no rodapé; fora deles caem na regra de "campo inexistente", e um campo do modelo não pode usar esses dois identificadores.
- Um percurso único (`TemplateStructure.walk_blocks()`) visita o corpo, as células, o cabeçalho e o rodapé; ele serve à unicidade de ids, às fontes existentes, às referências a campos, ao limite de 200 blocos e à lista de `asset_id` (`asset_ids()`).

**3. Imagens do modelo em tabela própria (`template_assets`).** Colunas: `id`, `owner_id` (FK `users`, CASCADE), `template_id` (FK `templates`, CASCADE), `role` (`logo|image`), `mime` (`image/png|image/jpeg`), `width_px`, `height_px`, `size_bytes`, `source` (`uploaded|extracted`), `content_encrypted` (BYTEA, `encrypt_bytes` com `ENCRYPTION_KEY`, `deferred` para listagens), `created_at`; CHECKs nos enums; índice por `template_id`; RLS `ENABLE`+`FORCE` com a política por dono. Alternativas descartadas: base64 dentro do JSONB do modelo (incha a linha lida em toda listagem e perde o isolamento por linha) e armazenamento em arquivo ou objeto (infraestrutura nova, sem a cifra e o backup que o banco já tem). Limite de 10 imagens e 2 MB cada deixa o pior caso em 20 MB por modelo.

**4. Onde mora o código (módulo `templates`).** `models/template_asset.py`, `repositories/template_asset_repository.py`, `schemas/assets.py`, `services/asset_service.py` (`TemplateAssetService`: enviar, listar, baixar, excluir, e `contents_for(template_id, asset_ids)` como interface pública para `reports`), `services/images.py` (validação e recodificação, função pura), `services/pdf_images.py` (extração, função pura) e `routers/template_assets.py` (as rotas sob `/api/v1/templates/{id}/assets`). `TemplateService.update` valida os `asset_id` da estrutura contra as imagens do modelo (mesmo módulo, via repository) e responde o **mesmo** 422 para inexistente, de outro modelo ou de outro dono. `TemplateService.reimport` apaga as imagens de origem "extraída" antes de enfileirar; a exclusão do modelo leva as imagens pela FK.

**5. Validação e recodificação da imagem.** Lê no máximo 2 MB + 1 byte. Pillow detecta o formato pelo **conteúdo**; só PNG e JPEG passam. Lê o tamanho do cabeçalho antes de decodificar e recusa acima de 4000 x 4000 (barra bomba de descompressão); só então decodifica e **regrava** a imagem (PNG otimizado ou JPEG com qualidade 92), sem EXIF, GPS nem perfil embutido; PNG animado vira o primeiro quadro. Erros viram códigos fixos (`not_image`, `too_large`, `too_many_pixels`) mapeados para 422 sem eco do conteúdo. Alternativa descartada: guardar os bytes originais depois de só validar (mantém metadados e qualquer carga escondida no arquivo).

**6. Extração do logo do PDF original, na tarefa de importação.** Depois de a estrutura da IA ser validada, usa o `pypdfium2` (já dependência) para listar os objetos de imagem de cada página (`get_objects` com o filtro de imagem), obter o bitmap e a posição (`get_bounds`). Filtros: descarta imagem com menos de 24 px em algum lado e a que cobre mais de 80% da área da página (página escaneada ou fundo). Ordena por página, de cima para baixo e da esquerda para a direita, e guarda no máximo 10. O pareamento é por ordem de leitura: as imagens ordenadas vão para os blocos de imagem **sem arquivo**, em ordem de documento (cabeçalho, corpo, rodapé); sobra de imagem é descartada (não vira dado guardado) e sobra de bloco fica como espaço reservado. Cada imagem passa pela mesma recodificação do envio. A extração é opcional: se falhar, a importação continua e só registra o código `image_extraction_failed` em log; nesse caso o profissional envia o logo. A sondagem com um PDF fictício confirmou que o bitmap só mantém a máscara de transparência quando obtido com renderização (`get_bitmap(render=True)`); sem ela o fundo transparente do logo viraria opaco, então a extração usa sempre a renderização.

**7. A IA nunca escolhe imagem.** O texto do pedido manda omitir `asset_id`, e `parse_structure` **remove** qualquer `asset_id` do JSON antes de validar (percorrendo blocos, células, cabeçalho e rodapé). Só o sistema liga imagem a bloco. Isso evita que a IA invente ou cole um identificador e que um identificador vindo de fora seja aceito por engano.

**8. Prompt v2.** O `_SYSTEM` passa a descrever as novas propriedades (cores, bordas, espaçamentos, estilo de tabela, `row`, cabeçalho e rodapé, marcadores de página), com as unidades. `MAX_TOKENS` sobe de 8000 para 12000, porque o JSON v2 é maior. O envio continua só com as imagens das páginas e as instruções (sem dado de paciente, sem nome de arquivo).

**9. API.** `POST /api/v1/templates/{id}/assets` (multipart: `file`, `role`): 201 com `{id, role, mime, width_px, height_px, source}`; 404 do modelo, 409 em "importando" ou "falho", 422 de imagem inválida ou de limite. `GET` da coleção (só metadados), `GET /{asset_id}` (bytes com `Content-Type` da imagem, `Cache-Control: no-store` e `X-Content-Type-Options: nosniff`), `DELETE /{asset_id}` (204; 409 se a estrutura atual do modelo usa a imagem). Admin recebe 403 (`CurrentProfessional`), laudo ou modelo de outro dono responde 404 idêntico ao inexistente. O nome do arquivo enviado nunca é guardado nem logado.

**10. Imagens no laudo (`report_assets`).** O laudo guarda a estrutura copiada; as imagens dela precisam de cópia pelo mesmo motivo (o modelo pode ser excluído). Tabela `report_assets`: `id`, `owner_id` (FK `users`, CASCADE), `report_id` (FK `reports`, CASCADE, o que leva a exclusão do paciente junto), `asset_id` (o mesmo identificador citado na estrutura copiada), `role`, `mime`, `width_px`, `height_px`, `content_encrypted` (BYTEA), `created_at`, único `(report_id, asset_id)`, RLS por dono. `ReportService.create` chama `TemplateAssetService.contents_for(template_id, structure.asset_ids())` e copia na mesma transação da criação. É trabalho leve (no máximo 10 imagens de 2 MB), por isso fica na requisição, sem a fila. Não há rota nova: o exportador lê as cópias pelo service do laudo na fase seguinte. Uma imagem que, por corrida, não exista mais na hora da cópia é pulada, e o exportador trata a ausência como espaço reservado. Alternativa descartada: guardar as imagens dentro do JSON cifrado do laudo (cada edição de campo reescreveria megabytes).

**11. Logs.** Logger `saudia.templates`, `event=<nome> template=<id> asset=<id> code=<código|->`, com contagens (`count=N`) na extração. Nunca bytes, nome de arquivo enviado, texto do PDF ou estrutura. `saudia.reports` registra a cópia só com o id do laudo e a contagem.

**12. Testes.** Unitários em tabela do schema v2 (cada propriedade válida e inválida, v1 antigo, ids repetidos em célula, marcador de página fora do rodapé, pesos de coluna), da recodificação (PNG e JPEG fictícios gerados com Pillow, EXIF com localização, arquivo `.png` falso, pixels demais) e da extração (PDF fictício com imagem pequena, imagem de página inteira, duas imagens), esta com um gerador de PDF com imagem em `tests/support/pdfs.py`. Integração: RLS direta, isolamento por HTTP e varredura de rotas, cifra lida na coluna, cascatas (reimportar, excluir modelo, excluir laudo e paciente), `caplog` sem bytes nem nome de arquivo, o executor de importação com IA simulada **inspecionando o pedido recebido** e a criação de laudo copiando as imagens. Dados e imagens só fictícios.

## Risks / Trade-offs

- [A IA estima mal cores, espaçamentos e larguras] → o profissional revisa e edita a estrutura antes de confirmar; a qualidade real só poderá ser medida com uma chave de IA de verdade (ainda não existe), então os testes cobrem o contrato e não a fidelidade.
- [Pareamento por ordem liga o logo ao bloco errado] → fica visível na revisão; o profissional corrige ligando outra imagem ao bloco (`PATCH`) ou enviando a certa.
- [Logo em vetor ou desenhado no PDF não é extraído] → o bloco fica como espaço reservado e o envio manual cobre; suporte a SVG fica para depois.
- [Imagem maliciosa (bomba de descompressão, carga escondida)] → limites de bytes e pixels antes de decodificar e recodificação completa; o Pillow é varrido pelo CI de dependências.
- [Estrutura maior encarece e atrasa a importação] → aceito: a importação roda na fila; o limite de 12000 tokens cobre o formato novo.
- [Aninhamento limitado a um nível (linha com células de blocos simples)] → cobre cabeçalhos e rodapés típicos; tabelas dentro de colunas ficam para uma evolução.
- [Laudos e modelos antigos não têm imagens] → o exportador trata imagem ausente como espaço reservado; para um modelo antigo ganhar o logo basta enviar a imagem e ligá-la ao bloco, ou reimportar.

## Migration Plan

Migração 0008 aditiva (`template_assets`, `report_assets`, índices, RLS e políticas). Rollback: `alembic downgrade 0007` (derruba `report_assets` e depois `template_assets`, com as políticas). Sem backfill e sem mudança nos dados v1. O worker precisa ser reiniciado para carregar o novo executor de importação.

## Open Questions

- Algum modelo da clínica usa logo em vetor ou fundo de página? Se usar, entra numa fase própria (SVG ou imagem de fundo), sem mudar estas specs.
- Vale limitar o tamanho em pixels do logo exportado para o PDF não ficar pesado? É decisão do exportador, na fase seguinte.
