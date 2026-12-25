# report-export Specification

## Purpose

Entregar ao profissional o laudo aprovado como arquivo PDF ou Word que reproduz o design do modelo dele, gerado na hora, sem ser guardado, com o conteúdo clínico protegido e fora de qualquer log.

## Requirements

### Requirement: Exportação do laudo aprovado
O sistema SHALL permitir que o profissional dono exporte um laudo **aprovado** em PDF ou em Word por `GET /api/v1/reports/{id}/export?format=pdf|docx`, SHALL gerar o arquivo na hora, SHALL NOT guardá-lo em disco nem no banco, e SHALL recusar o formato desconhecido ou ausente com 422.

#### Scenario: Exportar em PDF
- **GIVEN** um laudo aprovado
- **WHEN** o profissional pede `format=pdf`
- **THEN** a resposta é 200 com o tipo `application/pdf` e um arquivo PDF válido

#### Scenario: Exportar em Word
- **GIVEN** um laudo aprovado
- **WHEN** o profissional pede `format=docx`
- **THEN** a resposta é 200 com o tipo de documento Word e um arquivo que o python-docx consegue abrir

#### Scenario: Formato inválido
- **WHEN** o profissional pede um formato diferente de `pdf` ou `docx`, ou não informa o formato
- **THEN** a resposta é 422 e nada é gerado

#### Scenario: Arquivo não é guardado
- **WHEN** o profissional exporta um laudo duas vezes
- **THEN** nenhuma tabela ganha linha e nenhum arquivo é gravado em disco

### Requirement: Somente laudo aprovado é exportado
O sistema SHALL recusar com 409 a exportação de um laudo em qualquer estado diferente de "aprovado", SHALL NOT revelar o conteúdo nessa recusa, e SHALL passar a recusar a exportação de um laudo aprovado que for editado, até que ele seja aprovado de novo.

#### Scenario: Rascunho, gerando ou falho
- **WHEN** o profissional tenta exportar um laudo em rascunho, "gerando" ou "falho"
- **THEN** a resposta é 409 e nenhum arquivo é gerado

#### Scenario: Aprovado e depois editado
- **GIVEN** um laudo aprovado que foi exportado
- **WHEN** o profissional edita um campo e tenta exportar sem aprovar de novo
- **THEN** a resposta é 409

### Requirement: Preenchimento dos campos no texto
O sistema SHALL trocar cada marcador `{{campo}}` do texto dos blocos pelo valor do campo: o valor guardado no modelo para campo fixo e o valor do laudo para campo variável, SHALL deixar em branco o campo variável sem valor, SHALL NOT deixar nenhum marcador visível no arquivo, e SHALL trocar `{{pagina}}` e `{{total_paginas}}` pelo número da página e pelo total no cabeçalho e no rodapé.

#### Scenario: Campo variável preenchido
- **GIVEN** um laudo aprovado cujo campo "avaliacao_geral" tem um texto fictício
- **WHEN** o laudo é exportado em PDF e em Word
- **THEN** o texto aparece no lugar do marcador nos dois arquivos e o marcador não aparece

#### Scenario: Campo fixo
- **GIVEN** um bloco que referencia um campo fixo com valor no modelo
- **WHEN** o laudo é exportado
- **THEN** o valor do campo fixo aparece no arquivo

#### Scenario: Campo variável em branco
- **GIVEN** um campo variável sem valor no laudo
- **WHEN** o laudo é exportado
- **THEN** o lugar do campo fica em branco, sem o marcador e sem a palavra "None"

#### Scenario: Número de página no rodapé
- **GIVEN** um rodapé com "Página {{pagina}} de {{total_paginas}}" e um laudo de mais de uma página
- **WHEN** o laudo é exportado em PDF
- **THEN** cada página mostra o próprio número e o total de páginas

### Requirement: PDF fiel ao design do modelo
O sistema SHALL produzir o PDF com o tamanho e a orientação da página, as margens, os estilos de fonte e de cor, o espaçamento, o fundo, a borda, as tabelas estilizadas, as linhas de células lado a lado, as divisórias e as imagens da estrutura do laudo, SHALL repetir o cabeçalho e o rodapé conforme a estrutura (cabeçalho só na primeira página, se for o caso), e SHALL embutir no arquivo as fontes que usa.

#### Scenario: Página e margens
- **GIVEN** uma estrutura Letter em paisagem com margens declaradas
- **WHEN** o laudo é exportado em PDF
- **THEN** as páginas têm o tamanho e a orientação declarados

#### Scenario: Cabeçalho só na primeira página
- **GIVEN** uma estrutura com cabeçalho e `header_pages` "first" e um laudo de duas páginas
- **WHEN** o laudo é exportado em PDF
- **THEN** o texto do cabeçalho aparece só na primeira página

#### Scenario: Tabela e linha de células
- **GIVEN** uma estrutura com uma tabela de três colunas e uma linha com logo e dados da clínica lado a lado
- **WHEN** o laudo é exportado em PDF
- **THEN** o texto da tabela e da linha aparece no arquivo, na ordem da estrutura

#### Scenario: Fontes embutidas
- **WHEN** o laudo é exportado em PDF
- **THEN** o arquivo traz as fontes usadas embutidas, sem depender de fonte instalada no leitor

### Requirement: Word editável
O sistema SHALL produzir o Word com o tamanho e a orientação da página, as margens, o texto com fonte, cor e alinhamento do modelo, as tabelas e as linhas de células como tabelas do Word, as imagens, e o cabeçalho e o rodapé como cabeçalho e rodapé do documento (com cabeçalho distinto na primeira página, se for o caso e número de página como campo do Word), de modo que o profissional possa editar o texto no Word.

#### Scenario: Texto editável
- **GIVEN** um laudo aprovado com campos preenchidos
- **WHEN** o laudo é exportado em Word
- **THEN** o texto dos parágrafos e das células está no documento como texto, não como imagem

#### Scenario: Cabeçalho e rodapé do documento
- **GIVEN** uma estrutura com cabeçalho e rodapé
- **WHEN** o laudo é exportado em Word
- **THEN** o texto do cabeçalho e do rodapé está nas seções de cabeçalho e rodapé do documento, não no corpo

#### Scenario: Número de página
- **GIVEN** um rodapé com os marcadores de página e de total
- **WHEN** o laudo é exportado em Word
- **THEN** o rodapé contém os campos de número de página e de total de páginas do Word

### Requirement: Fontes livres no PDF e nome da fonte no Word
O sistema SHALL mapear, no PDF, o nome da fonte do modelo para uma fonte livre de métrica equivalente (Carlito para Calibri; Liberation Sans, Serif e Mono para Arial, Times New Roman e Courier New), SHALL usar uma fonte padrão para nome desconhecido, SHALL aplicar negrito e itálico do modelo, SHALL gravar no Word o nome da fonte do modelo como está, e SHALL NOT falhar a exportação por causa do nome da fonte.

#### Scenario: Nome conhecido no PDF
- **GIVEN** um modelo que usa a fonte "Calibri"
- **WHEN** o laudo é exportado em PDF
- **THEN** o arquivo usa a fonte livre equivalente

#### Scenario: Nome desconhecido
- **GIVEN** um modelo que usa a fonte "FonteInexistente"
- **WHEN** o laudo é exportado em PDF e em Word
- **THEN** a exportação conclui, o PDF usa a fonte padrão e o Word guarda o nome "FonteInexistente"

#### Scenario: Nome da fonte no Word
- **GIVEN** um modelo que usa a fonte "Calibri"
- **WHEN** o laudo é exportado em Word
- **THEN** o texto do documento usa a fonte "Calibri"

### Requirement: Imagens do laudo
O sistema SHALL desenhar as imagens a partir das cópias guardadas no próprio laudo, no tamanho e no alinhamento do bloco, e SHALL tratar uma imagem sem arquivo ou ausente como espaço em branco do tamanho do bloco, sem falhar.

#### Scenario: Logo no laudo
- **GIVEN** um laudo aprovado com um bloco de imagem ligado a uma cópia de logo
- **WHEN** o laudo é exportado em PDF e em Word
- **THEN** os dois arquivos contêm a imagem

#### Scenario: Imagem ausente
- **GIVEN** um bloco de imagem sem arquivo, ou cuja cópia não existe no laudo
- **WHEN** o laudo é exportado
- **THEN** a exportação conclui e o bloco fica em branco

### Requirement: Isolamento e entrega protegida
O sistema SHALL garantir, por filtro de dono na aplicação e por RLS no banco, que um profissional nunca exporte laudo de outro, SHALL responder 404 idêntico ao de laudo inexistente, SHALL negar ao admin qualquer acesso, e SHALL entregar o arquivo com `Cache-Control: no-store`, `X-Content-Type-Options: nosniff` e nome de arquivo neutro, sem nome de paciente, de modelo ou de arquivo de origem.

#### Scenario: Laudo de outro profissional
- **GIVEN** um laudo aprovado do profissional A
- **WHEN** o profissional B tenta exportá-lo
- **THEN** a resposta é 404, igual à de laudo inexistente, e nada é gerado

#### Scenario: Admin
- **WHEN** o admin chama a rota de exportação
- **THEN** a resposta é 403

#### Scenario: Cabeçalhos da resposta
- **WHEN** o profissional exporta um laudo aprovado
- **THEN** a resposta traz `Cache-Control: no-store`, `X-Content-Type-Options: nosniff` e um `Content-Disposition` com nome neutro e a extensão do formato

### Requirement: Exportação sem conteúdo em log
O sistema SHALL NOT gravar em log texto do laudo, valores de campos, nomes de paciente ou de arquivo, bytes de imagem ou o conteúdo do arquivo gerado, e SHALL registrar só identificadores, formato, estado e código.

#### Scenario: Exportar com sucesso e com recusa
- **GIVEN** um laudo com valores fictícios reconhecíveis
- **WHEN** o profissional exporta em PDF e em Word, e tenta exportar um laudo em rascunho
- **THEN** nenhum registro de log contém esses valores nem bytes do arquivo
