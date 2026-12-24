# Proposal

## Why

A exportação do laudo em PDF e Word (próxima fase) só pode reproduzir o que o modelo descreve, e hoje a estrutura do modelo é pobre: não guarda cor de fundo, bordas, estilo de tabela, espaçamento, cabeçalho e rodapé que se repetem, nem blocos lado a lado, e o bloco de imagem não tem o arquivo do logo. A primeira usuária precisa do laudo exportado **igual ao modelo dela**, com logo e design. Se o exportador fosse escrito antes, teria de ser refeito quando o formato crescesse. Esta mudança amplia o formato e a importação primeiro, para o exportador nascer uma vez só, contra o formato final.

## What Changes

- **Estrutura v2 do modelo (aditiva).** `schema_version` passa a aceitar 1 e 2. A v2 é a v1 mais campos opcionais com valor padrão; os modelos e laudos já gravados em v1 continuam válidos e inalterados. Novidades:
  - **Faixa 1 (propriedades):** espaçamento antes e depois, cor de fundo, borda e preenchimento nos blocos; na tabela, fundo e fonte do cabeçalho, linhas de grade, listras, larguras e alinhamento por coluna; na divisória, cor e espessura.
  - **Faixa 2 (estrutura):** cabeçalho e rodapé repetidos nas páginas (cabeçalho só na primeira página, se for o caso), com número de página; bloco de imagem ligado a um arquivo guardado (`asset_id`).
  - **Faixa 3 (colunas):** bloco `row` com 2 ou 3 células lado a lado (por exemplo logo à esquerda e dados da clínica à direita), cada célula com título, texto, imagem ou divisória.
- **Imagens do modelo (`template_assets`, migração 0008).** Novo armazenamento cifrado e isolado por RLS para o logo e outras imagens do modelo, com envio manual pelo profissional (PNG ou JPEG, validado e recodificado para remover metadados) e rotas de listar, baixar e excluir.
- **Extração do logo na importação.** Depois da estrutura, a tarefa `template.import` extrai as imagens raster embutidas no PDF original (`pypdfium2`, já usado), guarda-as como imagens do modelo e liga cada uma ao bloco de imagem correspondente pela ordem de leitura. A extração é feita no momento da importação porque o PDF original pode ser apagado depois. Falha na extração não falha a importação: o bloco fica sem arquivo e o profissional envia o logo.
- **Prompt de extração v2.** A IA passa a descrever também cores, bordas, espaçamentos, colunas, cabeçalho e rodapé no formato v2. O pedido continua levando só as páginas do modelo.
- **Imagens no laudo.** Ao criar um laudo, as imagens que a estrutura usa são **copiadas** para o laudo (`report_assets`, cifradas, com RLS), porque o laudo já guarda uma cópia da estrutura para sobreviver à exclusão do modelo e precisa guardar também as imagens dela.
- Dependência nova: nenhuma (`Pillow` e `pypdfium2` já estão no projeto).

## Capabilities

### New Capabilities
- `template-assets`: imagens do modelo (logo e outras): envio, extração do PDF original, validação e recodificação, armazenamento cifrado, ligação ao bloco de imagem, listagem, download, exclusão, ciclo de vida com a reimportação e a exclusão do modelo, isolamento entre profissionais e ausência de conteúdo em log.

### Modified Capabilities
- `template-structure`: formato versão 1 ou 2; novas propriedades visuais dos blocos; estilo de tabela e de divisória; cabeçalho e rodapé; bloco em linha com células; imagem ligada a um arquivo; limites contando blocos aninhados.
- `template-import`: a importação passa a extrair as imagens do PDF original e a pedir à IA a estrutura v2.
- `report-generation`: o laudo passa a guardar uma cópia cifrada das imagens do modelo que a estrutura usa.

## Impact

- **Módulos afetados:** `templates` (schema v2, `template_assets`, extração de imagens, rotas de imagens, prompt, validação de `asset_id` na edição); `reports` (cópia das imagens na criação, tabela `report_assets`); `shared/jobs` e `app/worker.py` sem mudança de contrato; `app/main.py` sem rota nova em outro módulo.
- **API:** `POST /api/v1/templates/{id}/assets` (multipart), `GET /api/v1/templates/{id}/assets`, `GET /api/v1/templates/{id}/assets/{asset_id}` (bytes da imagem) e `DELETE /api/v1/templates/{id}/assets/{asset_id}`. `PATCH /api/v1/templates/{id}` passa a aceitar a estrutura v2 e recusa `asset_id` que não é do modelo. Nenhuma rota nova em `reports`.
- **Banco:** migração 0008 com `template_assets` (FK `templates` e `users` com CASCADE) e `report_assets` (FK `reports` e `users` com CASCADE), `ENABLE`+`FORCE` RLS e política por dono nas duas.
- **LGPD/privacidade:** o logo não é dado de paciente, mas o arquivo vem do documento do profissional e pode trazer metadados; por isso é recodificado, cifrado em repouso, isolado por dono e nunca vai a log. As imagens extraídas não são enviadas à IA além das páginas que a importação já envia hoje. Nenhum dado de paciente entra nesta mudança.
- **Compatibilidade:** modelos e laudos em v1 continuam válidos. Laudos criados antes desta mudança não têm cópia de imagens; o exportador trata imagem ausente como espaço em branco.
- **Revisão humana:** sem mudança. O profissional revisa e confirma o modelo (agora também as imagens e o novo estilo) antes de qualquer laudo.

## Fora do escopo

- A exportação em PDF e Word (mudança `report-export`, a seguir), as fontes embutidas e o desenho final das páginas.
- A tela de revisão e de envio do logo (frontend, depende da `libPersonal`).
- Logo em vetor (SVG ou desenho vetorial dentro do PDF): só imagem raster é extraída; o envio manual aceita PNG e JPEG.
- Formatação dentro de um parágrafo (negrito no meio da frase), listas com marcadores, imagem de fundo ou marca d'água, texto em caixas posicionadas livremente e texto em várias colunas contínuas.
- Pré-visualização visual do modelo e comparação automática com o original.
- Imagens de pacientes ou anexos do laudo.
