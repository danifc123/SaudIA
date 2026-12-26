# patient-records Specification

## Purpose

Permitir que o profissional mantenha o cadastro mínimo dos seus pacientes, necessário para associar arquivos e laudos a cada um, com a regra de homônimos da convenção de arquivos e sem guardar identificadores além do necessário.

## Requirements

### Requirement: Cadastro mínimo de paciente
O sistema SHALL permitir que um profissional autenticado cadastre um paciente informando nome, número de identificação opcional e data de nascimento opcional, e SHALL registrar o paciente como pertencente a esse profissional. O sistema MUST NOT guardar CPF, telefone, e-mail ou endereço do paciente nesta fase.

#### Scenario: Cadastro com dados mínimos
- **GIVEN** um profissional autenticado
- **WHEN** ele cadastra um paciente fictício apenas com o nome
- **THEN** a resposta é 201 com o identificador do paciente, o nome, o número de identificação vazio e o paciente ativo, sem expor o identificador do dono

#### Scenario: Cadastro completo
- **GIVEN** um profissional autenticado
- **WHEN** ele cadastra um paciente com nome, número de identificação e data de nascimento
- **THEN** o paciente é criado com esses dados e pertence ao profissional que o criou

#### Scenario: Nome em branco
- **GIVEN** um profissional autenticado
- **WHEN** ele tenta cadastrar um paciente com nome vazio ou só com espaços
- **THEN** a resposta é 422 e nada é gravado

#### Scenario: Data de nascimento no futuro
- **GIVEN** um profissional autenticado
- **WHEN** ele informa uma data de nascimento posterior à data atual
- **THEN** a resposta é 422 e nada é gravado

#### Scenario: Campo fora do cadastro mínimo
- **GIVEN** um profissional autenticado
- **WHEN** ele envia um campo que não existe no cadastro, como CPF
- **THEN** a resposta é 422 e nada é gravado

### Requirement: Regra de homônimos
O sistema SHALL recusar com 409 o cadastro ou a edição que resulte em dois pacientes do mesmo profissional com o mesmo nome e o mesmo número de identificação, desconsiderando maiúsculas, minúsculas e espaços repetidos, e tratando a ausência de número como um valor. Pacientes de profissionais diferentes MUST NOT interferir entre si nessa regra.

#### Scenario: Mesmo nome sem número
- **GIVEN** um profissional com um paciente chamado "Maria Fictícia" sem número de identificação
- **WHEN** ele cadastra outro paciente "maria  fictícia" também sem número
- **THEN** a resposta é 409 e o segundo paciente não é criado

#### Scenario: Mesmo nome com números diferentes
- **GIVEN** um profissional com um paciente "Maria Fictícia" sem número
- **WHEN** ele cadastra "Maria Fictícia" com o número de identificação "0123"
- **THEN** o segundo paciente é criado

#### Scenario: Mesmo nome em profissionais diferentes
- **GIVEN** dois profissionais distintos
- **WHEN** cada um cadastra um paciente com o mesmo nome e sem número
- **THEN** ambos os cadastros são aceitos

### Requirement: Consulta e listagem de pacientes
O sistema SHALL listar apenas os pacientes ativos do profissional autenticado, em ordem alfabética, com busca opcional por parte do nome, e SHALL permitir incluir os arquivados por filtro explícito. O sistema SHALL permitir consultar um paciente do profissional pelo identificador.

#### Scenario: Listagem padrão
- **GIVEN** um profissional com pacientes ativos e arquivados
- **WHEN** ele lista os pacientes sem filtros
- **THEN** a resposta traz somente os ativos, em ordem alfabética por nome

#### Scenario: Busca por nome
- **GIVEN** um profissional com vários pacientes
- **WHEN** ele busca por parte do nome, sem diferenciar maiúsculas
- **THEN** a resposta traz somente os pacientes cujo nome contém o texto

#### Scenario: Incluir arquivados
- **GIVEN** um profissional com um paciente arquivado
- **WHEN** ele lista pedindo para incluir os arquivados
- **THEN** o paciente arquivado aparece na listagem

#### Scenario: Paginação
- **GIVEN** um profissional com mais pacientes do que o limite da página
- **WHEN** ele lista os pacientes
- **THEN** a resposta traz no máximo o limite informado (padrão 50, máximo 200) e permite avançar por deslocamento, sem nunca incluir pacientes de outros profissionais

#### Scenario: Consulta de paciente próprio
- **GIVEN** um paciente do profissional autenticado
- **WHEN** ele consulta o paciente pelo identificador
- **THEN** a resposta traz os dados cadastrais do paciente

### Requirement: Edição de paciente
O sistema SHALL permitir que o profissional altere nome, número de identificação e data de nascimento de um paciente seu, aplicando as mesmas validações do cadastro e a regra de homônimos, e MUST NOT permitir alterar o dono do paciente.

#### Scenario: Edição bem-sucedida
- **GIVEN** um paciente do profissional autenticado
- **WHEN** ele altera o nome com dados válidos
- **THEN** a resposta é 200 com os dados atualizados

#### Scenario: Edição que gera homônimo
- **GIVEN** dois pacientes do profissional, "Ana Fictícia" e "Bia Fictícia", ambos sem número
- **WHEN** ele renomeia "Bia Fictícia" para "Ana Fictícia"
- **THEN** a resposta é 409 e o nome original é mantido

#### Scenario: Troca de dono recusada
- **GIVEN** um paciente do profissional autenticado
- **WHEN** ele envia um identificador de dono na edição
- **THEN** a resposta é 422 e o dono não muda

### Requirement: Arquivar e desarquivar paciente
O sistema SHALL permitir arquivar um paciente, que o esconde das listagens padrão sem apagá-lo, e desarquivá-lo depois.

#### Scenario: Arquivamento
- **GIVEN** um paciente ativo do profissional
- **WHEN** ele arquiva o paciente
- **THEN** o paciente deixa de aparecer na listagem padrão e continua consultável pelo identificador

#### Scenario: Desarquivamento
- **GIVEN** um paciente arquivado do profissional
- **WHEN** ele desarquiva o paciente
- **THEN** o paciente volta à listagem padrão

### Requirement: Exclusão definitiva de paciente
O sistema SHALL permitir que o profissional exclua definitivamente um paciente seu, atendendo o direito de exclusão do titular, e SHALL exigir que o paciente esteja arquivado antes da exclusão, para evitar apagamento acidental.

#### Scenario: Exclusão de paciente arquivado
- **GIVEN** um paciente arquivado do profissional
- **WHEN** ele exclui o paciente
- **THEN** a resposta é 204 e o registro deixa de existir no banco

#### Scenario: Exclusão de paciente ativo
- **GIVEN** um paciente ativo do profissional
- **WHEN** ele tenta excluir o paciente
- **THEN** a resposta é 409 e o paciente permanece

### Requirement: Nada de paciente em log
O sistema MUST NOT registrar em log nome, data de nascimento ou número de identificação de paciente, nem o texto de busca, e SHALL registrar apenas o evento e os identificadores técnicos.

#### Scenario: Busca não vaza para o log
- **GIVEN** um profissional que busca pacientes por um nome fictício
- **WHEN** a requisição termina
- **THEN** os logs não contêm o texto buscado nem nomes de pacientes

### Requirement: Respostas de paciente sem cache
O sistema SHALL enviar `Cache-Control: no-store` em todas as respostas da API de pacientes, inclusive nas de erro, para que dado pessoal de paciente não fique guardado pelo navegador nem por intermediários.

#### Scenario: Listagem sem cache
- **GIVEN** um profissional autenticado
- **WHEN** ele lista os pacientes
- **THEN** a resposta traz `Cache-Control: no-store`

#### Scenario: Consulta e erro sem cache
- **WHEN** o profissional consulta um paciente, ou a requisição falha com 404 ou 409
- **THEN** a resposta também traz `Cache-Control: no-store`
