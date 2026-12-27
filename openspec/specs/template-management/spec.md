# template-management Specification

## Purpose

Permitir que cada profissional liste, revise, confirme, reimporte e apague os seus modelos de laudo e o PDF original, com isolamento total entre profissionais.

## Requirements

### Requirement: Vários modelos por profissional
O sistema SHALL permitir que o profissional mantenha vários modelos (avaliação, evolução, alta etc.), identificados por nome único dentro da sua conta, e SHALL listar apenas os dele, com filtro opcional por estado.

#### Scenario: Listagem dos próprios modelos
- **GIVEN** um profissional com três modelos em estados diferentes
- **WHEN** ele lista os modelos, com ou sem filtro por estado
- **THEN** a resposta traz somente os dele, sem o conteúdo do PDF original

### Requirement: Revisão e edição do modelo
O sistema SHALL permitir que o profissional edite o nome, os blocos e os campos de um modelo em revisão ou confirmado, inclusive alternar um campo entre fixo e variável, e SHALL revalidar a estrutura a cada edição.

#### Scenario: Alternar campo para variável
- **GIVEN** um modelo em revisão com um campo fixo
- **WHEN** o profissional o marca como variável e informa a instrução
- **THEN** a estrutura é atualizada e a consulta mostra o campo como variável

#### Scenario: Edição inválida
- **WHEN** a edição deixa a estrutura inválida
- **THEN** a resposta é 422 e o modelo permanece como estava

#### Scenario: Edição de modelo ainda importando
- **GIVEN** um modelo em estado "importando"
- **WHEN** o profissional tenta editar a estrutura
- **THEN** a resposta é 409 e nada muda

### Requirement: Confirmação do modelo
O sistema SHALL exigir que o profissional confirme o modelo depois de revisá-lo, e SHALL tratar como apto para gerar laudos somente o modelo confirmado, com a data da confirmação. Qualquer edição da estrutura SHALL devolver o modelo para "em revisão".

#### Scenario: Confirmar modelo revisado
- **GIVEN** um modelo em revisão com estrutura válida
- **WHEN** o profissional o confirma
- **THEN** o modelo passa a "confirmado" com a data da confirmação

#### Scenario: Confirmar modelo sem estrutura
- **GIVEN** um modelo que falhou ou ainda está importando
- **WHEN** o profissional tenta confirmá-lo
- **THEN** a resposta é 409 e o estado não muda

#### Scenario: Edição após a confirmação
- **GIVEN** um modelo confirmado
- **WHEN** o profissional edita um campo
- **THEN** o modelo volta para "em revisão" e precisa ser confirmado de novo

### Requirement: Reimportação
O sistema SHALL permitir reimportar um modelo a partir do PDF original guardado, repetindo a extração em segundo plano e substituindo a estrutura, e SHALL recusar a reimportação quando o original tiver sido apagado.

#### Scenario: Reimportar com o original guardado
- **GIVEN** um modelo com o PDF original guardado
- **WHEN** o profissional pede a reimportação
- **THEN** a resposta é 202, o modelo volta a "importando" e uma nova tarefa é enfileirada

#### Scenario: Reimportar sem o original
- **GIVEN** um modelo cujo original foi apagado
- **WHEN** o profissional pede a reimportação
- **THEN** a resposta é 409 informando que o original não existe mais

### Requirement: Download e exclusão do PDF original
O sistema SHALL permitir que somente o dono baixe o PDF original (descriptografado na hora) e o apague a qualquer momento, sem apagar o modelo já extraído.

#### Scenario: Baixar o original
- **GIVEN** um modelo com o original guardado
- **WHEN** o dono pede o download
- **THEN** recebe o mesmo PDF que enviou

#### Scenario: Apagar o original
- **GIVEN** um modelo com o original guardado
- **WHEN** o dono apaga o original
- **THEN** o PDF cifrado é removido do banco, o modelo continua com a estrutura e o download passa a responder 404

### Requirement: Exclusão do modelo
O sistema SHALL permitir que o dono exclua definitivamente um modelo, removendo junto a estrutura e o PDF original.

#### Scenario: Excluir modelo
- **GIVEN** um modelo com estrutura e original
- **WHEN** o dono o exclui
- **THEN** nada do modelo resta no banco e a consulta passa a responder 404

### Requirement: Isolamento de modelos entre profissionais
O sistema SHALL isolar os modelos por RLS no banco e por filtro de dono na aplicação, de modo que um profissional nunca liste, leia, edite, confirme, reimporte, baixe o original ou exclua o modelo de outro, e SHALL responder 404, igual ao de um modelo inexistente, quando o identificador pertence a outro. O admin SHALL NOT acessar nenhum modelo.

#### Scenario: Acesso a modelo de outro profissional
- **GIVEN** um modelo do profissional A
- **WHEN** o profissional B tenta consultar, editar, confirmar, reimportar, baixar o original ou excluir esse modelo
- **THEN** todas as respostas são 404, idênticas às de um identificador inexistente, e o modelo não muda

#### Scenario: Listagem isolada
- **GIVEN** modelos dos profissionais A e B
- **WHEN** o profissional A lista os modelos
- **THEN** a resposta traz somente os de A

#### Scenario: Leitura direta no banco no contexto de outro dono
- **GIVEN** modelos de A e B e uma transação no contexto de A
- **WHEN** uma consulta sem filtro lê toda a tabela de modelos
- **THEN** o banco devolve somente as linhas de A

#### Scenario: Admin sem acesso
- **WHEN** o admin tenta listar, consultar ou baixar um modelo
- **THEN** a resposta é 403

### Requirement: Respostas de modelo sem cache
O sistema SHALL enviar `Cache-Control: no-store` em todas as respostas da API de modelos, inclusive nas de erro, para que a estrutura do modelo e o estado da importação não fiquem guardados pelo navegador nem por intermediários.

#### Scenario: Listagem e consulta sem cache
- **GIVEN** um profissional autenticado
- **WHEN** ele lista ou consulta um modelo
- **THEN** a resposta traz `Cache-Control: no-store`

#### Scenario: Erro sem cache
- **WHEN** a requisição falha com 401, 404, 409 ou 422
- **THEN** a resposta também traz `Cache-Control: no-store`

#### Scenario: Rota apenas parecida
- **WHEN** uma rota fora do prefixo de modelos, como `/health`, é consultada
- **THEN** o cabeçalho não é alterado
