# report-review Specification

## Purpose

Permitir que o profissional revise o rascunho do laudo campo a campo, aprove-o de forma explícita e controle o ciclo de vida do laudo, com o conteúdo protegido e invisível para qualquer outro profissional e para o admin.

## ADDED Requirements

### Requirement: Consulta dos laudos
O sistema SHALL permitir que o profissional liste os próprios laudos (com filtro de estado e de paciente e paginação) e consulte um laudo com seu estado, a estrutura do modelo usada, os valores dos campos, os campos em branco, os arquivos usados e os não usados com o motivo e, em caso de falha, o código. A listagem SHALL NOT trazer o conteúdo do laudo.

#### Scenario: Listar
- **GIVEN** laudos do profissional em estados diferentes
- **WHEN** ele lista com o filtro "rascunho"
- **THEN** a resposta traz só os rascunhos, sem valores de campos

#### Scenario: Consultar um rascunho
- **GIVEN** um laudo em rascunho
- **WHEN** o profissional o consulta
- **THEN** a resposta traz os valores dos campos, quais estão em branco e a trilha dos arquivos usados e não usados

### Requirement: Edição dos campos variáveis
O sistema SHALL permitir editar os valores dos campos **variáveis** de um laudo em rascunho ou aprovado, SHALL validar cada valor pelo tipo do campo, SHALL recusar campos desconhecidos ou fixos, e SHALL devolver um laudo aprovado ao estado de rascunho quando ele for editado. A edição SHALL NOT ser aceita em laudo "gerando" ou "falho".

#### Scenario: Editar um campo
- **GIVEN** um laudo em rascunho
- **WHEN** o profissional altera o valor de um campo variável
- **THEN** o novo valor é gravado e o laudo continua em rascunho

#### Scenario: Valor inválido ou campo fixo
- **WHEN** o profissional envia uma data inválida para um campo de data, ou tenta editar um campo fixo ou inexistente
- **THEN** a resposta é 422 e nada muda

#### Scenario: Editar depois de aprovar
- **GIVEN** um laudo aprovado
- **WHEN** o profissional edita um campo
- **THEN** o laudo volta a rascunho e perde a data de aprovação

#### Scenario: Laudo ainda gerando
- **WHEN** o profissional tenta editar um laudo "gerando" ou "falho"
- **THEN** a resposta é 409

### Requirement: Aprovação explícita
O sistema SHALL permitir aprovar somente um laudo em rascunho, registrando a data da aprovação, e SHALL tratar o estado "aprovado" como a única condição para a emissão do laudo (a exportação é uma fase seguinte). A IA SHALL NOT aprovar nem alterar o estado de um laudo.

#### Scenario: Aprovar
- **GIVEN** um laudo em rascunho
- **WHEN** o profissional o aprova
- **THEN** o laudo fica "aprovado" com a data da aprovação

#### Scenario: Aprovar o que não é rascunho
- **WHEN** o profissional tenta aprovar um laudo "gerando" ou "falho"
- **THEN** a resposta é 409 e nada muda

### Requirement: Nova tentativa e exclusão
O sistema SHALL permitir repetir a geração de um laudo "falho" com os mesmos arquivos confirmados (202, volta a "gerando"), SHALL recusar a repetição em qualquer outro estado, e SHALL permitir excluir definitivamente o laudo em qualquer estado, apagando o conteúdo.

#### Scenario: Repetir
- **GIVEN** um laudo "falho"
- **WHEN** o profissional pede para tentar de novo
- **THEN** a resposta é 202, uma nova tarefa é enfileirada e o laudo volta a "gerando"

#### Scenario: Repetir fora do estado falho
- **WHEN** o profissional pede para repetir um laudo "gerando", em rascunho ou aprovado
- **THEN** a resposta é 409

#### Scenario: Excluir
- **WHEN** o profissional exclui um laudo
- **THEN** o laudo e todo o seu conteúdo somem e consultas posteriores respondem 404

### Requirement: Conteúdo protegido no banco
O sistema SHALL guardar a cópia da estrutura do modelo, os valores dos campos e a trilha dos arquivos de um laudo cifrados, SHALL manter em claro apenas identificadores, estado, códigos e datas, e SHALL manter o laudo mesmo que o modelo seja alterado ou excluído depois. A exclusão definitiva de um paciente SHALL excluir os laudos dele.

#### Scenario: Conteúdo cifrado
- **GIVEN** um laudo com valores de campos reconhecíveis
- **WHEN** as colunas da tabela são lidas diretamente no banco
- **THEN** nenhum valor de campo, nome de arquivo ou texto do modelo aparece em claro

#### Scenario: Modelo excluído depois
- **GIVEN** um laudo gerado de um modelo
- **WHEN** o modelo é excluído
- **THEN** o laudo continua consultável com a estrutura que tinha na geração

#### Scenario: Paciente excluído
- **WHEN** o paciente arquivado é excluído definitivamente
- **THEN** os laudos dele são excluídos junto

### Requirement: Isolamento dos laudos entre profissionais
O sistema SHALL garantir, por filtro de dono na aplicação e por RLS no banco, que um profissional nunca veja, edite, aprove, repita ou exclua laudo de outro, SHALL responder 404 idêntico ao de laudo inexistente, e SHALL negar ao admin qualquer acesso aos laudos.

#### Scenario: Acesso a laudo de outro profissional
- **GIVEN** um laudo do profissional A
- **WHEN** o profissional B tenta consultar, editar, aprovar, repetir ou excluir esse laudo
- **THEN** a resposta é 404, igual à de um laudo inexistente, e nada muda

#### Scenario: Listagem isolada
- **GIVEN** laudos de dois profissionais
- **WHEN** cada um lista os seus
- **THEN** cada resposta traz só os laudos do próprio dono

#### Scenario: Leitura direta no banco no contexto de outro dono
- **GIVEN** um laudo do profissional A
- **WHEN** uma consulta roda no banco com o contexto do profissional B
- **THEN** a linha não é devolvida

#### Scenario: Admin sem acesso
- **WHEN** o admin chama qualquer rota de laudos
- **THEN** a resposta é 403

### Requirement: Sem dado sensível em log
O sistema SHALL NOT gravar em log valores de campos, nomes de paciente ou de arquivo e texto de laudo em nenhuma operação de revisão, e SHALL registrar apenas identificadores, estados e códigos.

#### Scenario: Edição, aprovação e exclusão
- **GIVEN** valores fictícios reconhecíveis nos campos
- **WHEN** o profissional edita, aprova e exclui um laudo
- **THEN** nenhum registro de log contém esses valores
