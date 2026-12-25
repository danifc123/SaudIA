# template-assets Specification

## Purpose

Guardar com segurança as imagens do modelo de laudo (logo e outras), enviadas pelo profissional ou extraídas do PDF original, para que o laudo exportado reproduza o visual do modelo, com o arquivo cifrado, isolado por dono e sem aparecer em log.

## Requirements

### Requirement: Envio de imagem pelo profissional
O sistema SHALL permitir que o profissional autenticado envie uma imagem para um modelo seu em revisão ou confirmado e SHALL responder com o identificador, o papel (logo ou imagem), o tipo, as dimensões e a origem "enviada". O admin SHALL NOT usar esta função.

#### Scenario: Enviar o logo
- **GIVEN** um modelo em revisão
- **WHEN** o profissional envia um PNG válido como logo
- **THEN** a resposta é 201 com o identificador da imagem e a origem "enviada"

#### Scenario: Modelo ainda importando ou falho
- **WHEN** o profissional envia uma imagem para um modelo "importando" ou "falho"
- **THEN** a resposta é 409 e nada é gravado

#### Scenario: Admin
- **WHEN** o admin chama qualquer rota de imagens
- **THEN** a resposta é 403

### Requirement: Validação e recodificação da imagem
O sistema SHALL aceitar somente PNG ou JPEG reconhecidos pelo **conteúdo** (não pelo nome nem pelo tipo informado), com até 2 MB e 4000 por 4000 pixels, SHALL recusar com 422 qualquer outro arquivo, e SHALL recodificar a imagem aceita para remover metadados (como EXIF e localização) antes de guardá-la.

#### Scenario: Arquivo que não é imagem
- **WHEN** o profissional envia um arquivo chamado "logo.png" cujo conteúdo não é uma imagem PNG ou JPEG
- **THEN** a resposta é 422 e nada é gravado

#### Scenario: Imagem grande demais
- **WHEN** o profissional envia uma imagem acima de 2 MB ou de 4000 por 4000 pixels
- **THEN** a resposta é 422 e nada é gravado

#### Scenario: Metadados removidos
- **GIVEN** um JPEG fictício com metadados de câmera e localização
- **WHEN** o profissional o envia e depois baixa a imagem
- **THEN** o arquivo devolvido não contém esses metadados

### Requirement: Limite de imagens por modelo
O sistema SHALL aceitar no máximo 10 imagens por modelo e SHALL recusar o envio seguinte com 422 e mensagem clara.

#### Scenario: Passar do limite
- **GIVEN** um modelo com 10 imagens
- **WHEN** o profissional envia mais uma
- **THEN** a resposta é 422 e o modelo continua com 10

### Requirement: Imagem cifrada e sem conteúdo em log
O sistema SHALL guardar o conteúdo de cada imagem cifrado em repouso, SHALL manter em claro apenas identificadores, papel, tipo, dimensões, origem e datas, e SHALL NOT gravar bytes, nomes de arquivo enviados ou conteúdo de imagem em log, registrando só identificadores, estados e códigos.

#### Scenario: Conteúdo cifrado
- **GIVEN** uma imagem enviada com bytes reconhecíveis
- **WHEN** a coluna da tabela é lida diretamente no banco
- **THEN** os bytes da imagem não aparecem em claro

#### Scenario: Log sem conteúdo
- **GIVEN** uma imagem com nome de arquivo reconhecível
- **WHEN** o profissional envia, baixa e exclui a imagem
- **THEN** nenhum registro de log contém o nome do arquivo nem os bytes

### Requirement: Consulta, download e exclusão de imagens
O sistema SHALL permitir ao dono listar as imagens do modelo (só metadados), baixar o conteúdo de uma imagem com o tipo correto e sem permitir cache, e excluí-la, SHALL recusar com 409 a exclusão de uma imagem que a estrutura atual do modelo ainda usa, e SHALL manter a exclusão da imagem independente da exclusão do PDF original.

#### Scenario: Listar e baixar
- **GIVEN** um modelo com um logo
- **WHEN** o dono lista as imagens e baixa o logo
- **THEN** a listagem traz só metadados e o download devolve a imagem com o tipo correto e sem cache

#### Scenario: Excluir imagem em uso
- **GIVEN** um bloco de imagem da estrutura ligado a uma imagem
- **WHEN** o dono tenta excluir essa imagem
- **THEN** a resposta é 409 e a imagem continua

#### Scenario: Excluir imagem livre
- **GIVEN** uma imagem que nenhum bloco usa
- **WHEN** o dono a exclui
- **THEN** a resposta é 204 e consultas posteriores respondem 404

### Requirement: Ligação da imagem ao bloco
O sistema SHALL aceitar, na edição da estrutura do modelo, que um bloco de imagem aponte somente para uma imagem **do próprio modelo**, SHALL recusar com 422 um identificador de imagem inexistente, de outro modelo ou de outro profissional, e SHALL NOT revelar a diferença entre esses casos.

#### Scenario: Ligar o logo ao bloco
- **GIVEN** um modelo com um bloco de imagem e uma imagem enviada
- **WHEN** o profissional edita a estrutura apontando o bloco para a imagem
- **THEN** a edição é aceita e o modelo volta para revisão

#### Scenario: Imagem de outro modelo ou de outro profissional
- **WHEN** a estrutura aponta para uma imagem que pertence a outro modelo ou a outro profissional
- **THEN** a resposta é 422, igual à de uma imagem inexistente, e a estrutura não muda

### Requirement: Ciclo de vida das imagens do modelo
O sistema SHALL excluir as imagens de origem "extraída" quando o modelo for reimportado e SHALL manter as de origem "enviada", SHALL excluir todas as imagens quando o modelo for excluído e SHALL manter as imagens quando apenas o PDF original for apagado.

#### Scenario: Reimportar
- **GIVEN** um modelo com um logo extraído e um enviado
- **WHEN** o profissional reimporta o modelo
- **THEN** o logo extraído some e o enviado continua

#### Scenario: Excluir o modelo
- **WHEN** o profissional exclui o modelo
- **THEN** todas as imagens dele são excluídas

#### Scenario: Apagar só o PDF original
- **WHEN** o profissional apaga o PDF original do modelo
- **THEN** as imagens do modelo continuam

### Requirement: Isolamento das imagens entre profissionais
O sistema SHALL garantir, por filtro de dono na aplicação e por RLS no banco, que um profissional nunca liste, baixe, envie para modelo alheio nem exclua imagem de outro, SHALL responder 404 idêntico ao de imagem ou modelo inexistente, e SHALL negar ao admin qualquer acesso.

#### Scenario: Imagem de outro profissional
- **GIVEN** uma imagem do profissional A
- **WHEN** o profissional B tenta baixá-la ou excluí-la
- **THEN** a resposta é 404, igual à de uma imagem inexistente, e nada muda

#### Scenario: Leitura direta no banco no contexto de outro dono
- **GIVEN** uma imagem do profissional A
- **WHEN** uma consulta roda no banco com o contexto do profissional B
- **THEN** a linha não é devolvida
