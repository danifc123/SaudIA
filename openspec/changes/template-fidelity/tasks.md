# Tasks

## 1. Estrutura v2 (`templates/schemas/structure.py`)

- [x] 1.1 Testes unitários falhos em tabela, depois `schema_version` 1 ou 2 e as propriedades comuns dos blocos (`Border`, espaçamentos, fundo, borda, preenchimento, cores `#RRGGBB`, limites das medidas); verificar que uma estrutura v1 antiga sem nenhuma propriedade nova continua válida e devolvida igual, e que versão 3 e cor "azul" são recusadas
- [x] 1.2 Testes falhos, depois o estilo de tabela (`header_fill`, `header_font` existente em `styles.fonts`, `grid`, `stripe_fill`, `column_weights`, `column_align`) e de divisória (`color`, `thickness_pt`); verificar pesos ou alinhamentos com número diferente de colunas e fonte de cabeçalho inexistente recusados
- [x] 1.3 Testes falhos, depois `ImageBlock.asset_id` opcional, `Page.header`, `Page.footer`, `header_pages`, os marcadores `{{pagina}}` e `{{total_paginas}}` só no cabeçalho e no rodapé, e a recusa de campo do modelo com esses ids; verificar o marcador no corpo recusado como campo inexistente
- [x] 1.4 Testes falhos, depois `RowBlock` e `Cell` (2 a 3 células, `weight`, `valign`, blocos simples, sem tabela nem linha dentro da célula); verificar 1 e 4 células e tabela em célula recusados e logo mais dados da clínica aceitos
- [x] 1.5 Testes falhos, depois `walk_blocks()` e `asset_ids()` e a validação única sobre eles (ids únicos, fontes existentes, referências a campos, limite de 200 blocos contando células, cabeçalho e rodapé); verificar id repetido dentro de célula e estouro do limite por blocos aninhados

## 2. Imagens: validação e extração do PDF (funções puras)

- [x] 2.1 Testes unitários falhos, depois `services/images.py` (lê até 2 MB, detecta PNG ou JPEG pelo conteúdo, recusa acima de 4000 x 4000 antes de decodificar, regrava sem EXIF, GPS nem perfil, PNG animado vira o primeiro quadro, códigos `not_image`, `too_large`, `too_many_pixels`); verificar com imagens fictícias geradas pelo Pillow, um JPEG com EXIF de localização e um arquivo de texto chamado "logo.png"
- [x] 2.2 Estender `tests/support/pdfs.py` com um gerador de PDF com uma imagem fictícia posicionada e dimensionada (XObject de imagem) e escrever um teste de sondagem que lista os objetos de imagem pelo `pypdfium2`, obtém o bitmap e a posição; verificar que a imagem volta com as dimensões e a posição esperadas
- [x] 2.3 Testes falhos, depois `services/pdf_images.py` (descarta lado menor que 24 px e imagem acima de 80% da página, ordena por página, de cima para baixo e da esquerda para a direita, no máximo 10, devolve imagens recodificadas); verificar logo no topo, imagem de página inteira ignorada, duas imagens em ordem de leitura e PDF sem imagens

## 3. Persistência e isolamento

- [x] 3.1 Teste de migração falho, depois a migração 0008 (`template_assets` e `report_assets`, CHECKs de papel, tipo e origem, FKs com CASCADE, único `(report_id, asset_id)`, índices, RLS `ENABLE`+`FORCE` e política por dono nas duas); verificar com `upgrade` e `downgrade` e com `make migrate`
- [x] 3.2 Testes de integração do isolamento por RLS de `template_assets` (leitura sem filtro, inserção em nome de outro dono, alteração e exclusão ignoradas) antes do modelo e do repository; depois o modelo e o `TemplateAssetRepository` filtrando por dono, com `content_encrypted` carregado só sob demanda; verificar que falham sem a política e passam com ela
- [x] 3.3 Testes de integração do isolamento por RLS de `report_assets` antes do modelo e do repository em `reports`; depois o modelo e o `ReportAssetRepository`; verificar que a exclusão do laudo e a do paciente removem as imagens e que excluir o modelo não as remove

## 4. Imagens do modelo: serviço, edição e API

- [x] 4.1 Testes de integração falhos, depois `TemplateAssetService` (enviar com origem "enviada" cifrado, listar só metadados, baixar, excluir, limite de 10 imagens, 409 de exclusão de imagem usada pela estrutura, estado do modelo "importando" ou "falho" recusado, `contents_for` devolve os bytes só do dono); verificar a coluna lida direto no banco sem os bytes em claro
- [x] 4.2 Testes falhos, depois `TemplateService.update` validando os `asset_id` da estrutura contra as imagens do modelo (mesmo 422 para inexistente, de outro modelo e de outro dono) e `TemplateService.reimport` apagando só as imagens "extraídas"; verificar a edição que liga o logo, o 422 idêntico nos três casos e o envio mantido após reimportar
- [x] 4.3 Testes HTTP falhos, depois os schemas e as rotas `POST`, `GET` (coleção e item) e `DELETE` sob `/api/v1/templates/{id}/assets` com `CurrentProfessional`; verificar 201, 404 do modelo e da imagem, 409, 422 de arquivo inválido e de limite, `Content-Type` correto, `Cache-Control: no-store` e `nosniff` no download
- [x] 4.4 Testes de isolamento HTTP (404 idêntico ao inexistente em todas as rotas por id, listagem isolada, 403 do admin) e varredura de rotas exigindo `CurrentProfessional` nas novas; incluir o router em `app/main.py`; verificar a varredura passando
- [x] 4.5 Teste de log falho, depois o logger `saudia.templates` para envio, download e exclusão só com ids e códigos; verificar com `caplog` que o nome do arquivo enviado e os bytes não aparecem, em sucesso e em falha

## 5. Importação com estrutura v2 e extração do logo

- [x] 5.1 Testes falhos, depois `parse_structure` removendo qualquer `asset_id` do JSON da IA antes de validar (corpo, células, cabeçalho e rodapé) e o prompt v2 com `MAX_TOKENS` 12000; verificar que um `asset_id` inventado pela IA não chega à estrutura e que o pedido continua só com as imagens das páginas e as instruções
- [x] 5.2 Testes de integração falhos, depois o executor `template.import` guardando as imagens extraídas (origem "extraída", cifradas) e ligando-as aos blocos de imagem sem arquivo por ordem de leitura; verificar logo ligado, sobra de imagem descartada, sobra de bloco sem arquivo e PDF sem imagem
- [x] 5.3 Testes falhos, depois o tratamento da falha na extração: a importação chega a "em revisão", registra só o código `image_extraction_failed` e nada vaza em log; verificar com a extração forçada a falhar e com `caplog`
- [x] 5.4 Teste de integração do fluxo importar, reimportar com um logo enviado antes e conferir que o extraído é substituído e o enviado permanece; verificar com a IA simulada devolvendo estrutura v2 com cabeçalho e uma linha de duas células

## 6. Imagens no laudo

- [x] 6.1 Testes de integração falhos, depois `ReportService.create` copiando para `report_assets`, na mesma transação, as imagens que a estrutura usa (via `TemplateAssetService.contents_for`, cifradas) e ligando a dependência no router de laudos; verificar modelo com logo, modelo sem imagens, modelo excluído depois, laudo e paciente excluídos, e a coluna sem bytes em claro
- [x] 6.2 Teste de log falho, depois o registro da cópia só com o id do laudo e a contagem; verificar com `caplog` que nenhum byte de imagem aparece

## 7. Fechamento

- [x] 7.1 Teste ponta a ponta com IA simulada: importar um PDF fictício com imagem, revisar, enviar um logo, ligá-lo ao bloco, confirmar, criar o laudo, excluir o modelo e conferir que o laudo mantém a estrutura e a cópia da imagem; mais o caminho em que a extração falha e o logo vem do envio
- [x] 7.2 Rodar `make lint`, `make test` e `.claude/skills/revisar-spec/scripts/check_rules.py --base <commit da proposta>^` e verificar saída 0 e sem achados novos
- [x] 7.3 Anotar em `NOTAS-ATUALIZACAO-README.md` o que esta fase muda (estrutura v2, imagens do modelo, extração do logo, imagens no laudo, limites de 2 MB e 10 imagens, aviso de que a fidelidade da IA só será medida com chave real) e verificar que o arquivo continua fora do commit
