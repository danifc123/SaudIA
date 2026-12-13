# patient-data-isolation Specification

## Purpose

Garantir que cada profissional veja e altere somente os seus próprios registros de paciente, por duas camadas independentes (Row-Level Security no banco e filtro por dono na aplicação), e que o admin e usuários sem contexto nunca alcancem dados clínicos.

## Requirements

### Requirement: Isolamento por profissional na aplicação
O sistema SHALL filtrar todo acesso a pacientes pelo profissional autenticado, e SHALL responder 404, igual ao de um paciente inexistente, quando o identificador pertence a outro profissional, sem revelar que o registro existe.

#### Scenario: Consulta de paciente de outro profissional
- **GIVEN** um paciente do profissional A
- **WHEN** o profissional B consulta o identificador desse paciente
- **THEN** a resposta é 404, idêntica à de um identificador inexistente

#### Scenario: Edição, arquivamento e exclusão de paciente de outro profissional
- **GIVEN** um paciente do profissional A
- **WHEN** o profissional B tenta editar, arquivar, desarquivar ou excluir esse paciente
- **THEN** a resposta é 404 e o paciente não muda

#### Scenario: Listagem isolada
- **GIVEN** pacientes dos profissionais A e B
- **WHEN** o profissional A lista os pacientes
- **THEN** a resposta traz somente os pacientes de A

#### Scenario: Mesma pessoa atendida por dois profissionais
- **GIVEN** dois profissionais que atendem a mesma pessoa e cadastram, cada um, um paciente com o mesmo nome
- **WHEN** qualquer um deles lista ou consulta os pacientes
- **THEN** cada um vê apenas o seu registro, e os dois registros são independentes e invisíveis entre si

### Requirement: Isolamento por RLS no banco
O sistema SHALL manter a Row-Level Security ativada e forçada na tabela de pacientes, com uma política que só permite ler, inserir, alterar e excluir linhas cujo dono é o profissional do contexto da transação, de modo que o próprio banco recuse o acesso a registros de outro dono mesmo que a camada da aplicação falhe.

#### Scenario: Leitura de linhas de outro dono recusada pelo banco
- **GIVEN** pacientes dos profissionais A e B e uma transação com o contexto do profissional A
- **WHEN** uma consulta sem nenhum filtro lê toda a tabela de pacientes
- **THEN** o banco devolve somente as linhas de A

#### Scenario: Inserção em nome de outro dono recusada
- **GIVEN** uma transação com o contexto do profissional A
- **WHEN** ela tenta inserir um paciente com o dono B
- **THEN** o banco recusa a inserção

#### Scenario: Alteração e exclusão de linhas de outro dono sem efeito
- **GIVEN** uma transação com o contexto do profissional A
- **WHEN** ela tenta alterar ou excluir, sem filtro, linhas que pertencem a B
- **THEN** nenhuma linha de B é alterada ou excluída

#### Scenario: Sem contexto, sem dados
- **GIVEN** uma transação sem profissional definido no contexto
- **WHEN** ela lê a tabela de pacientes
- **THEN** o banco não devolve nenhuma linha

#### Scenario: RLS não pode ser desligada pela aplicação
- **GIVEN** a conexão usada pela aplicação
- **WHEN** a sessão tenta desativar a segurança por linha
- **THEN** o banco recusa ou continua aplicando a política

### Requirement: Aplicação sem privilégio de bypass
O sistema SHALL executar toda transação da aplicação com um papel de banco que não é superusuário, não ignora RLS e não é dono das tabelas, e SHALL reaplicar o contexto do profissional a cada nova transação da mesma sessão, de forma que a falta do contexto resulte em acesso negado e nunca em acesso irrestrito.

#### Scenario: Papel da aplicação
- **GIVEN** uma sessão aberta pela fábrica de sessões da aplicação
- **WHEN** ela consulta qual papel está em uso
- **THEN** o papel é o da aplicação, sem privilégio de superusuário nem de bypass de RLS

#### Scenario: Contexto reaplicado após commit
- **GIVEN** uma sessão com o contexto de um profissional que já fez commit de uma transação
- **WHEN** ela abre uma nova transação e consulta pacientes
- **THEN** o contexto continua valendo e somente os pacientes do profissional são devolvidos

### Requirement: Admin sem acesso a pacientes
O sistema MUST NOT permitir que o papel admin acesse qualquer rota de paciente, e a ausência de autenticação SHALL resultar em 401.

#### Scenario: Admin em rota de paciente
- **GIVEN** um admin autenticado
- **WHEN** ele chama qualquer rota de pacientes
- **THEN** a resposta é 403 e nenhum dado de paciente é lido

#### Scenario: Sem autenticação
- **GIVEN** uma requisição sem token
- **WHEN** ela chama qualquer rota de pacientes
- **THEN** a resposta é 401

#### Scenario: Conta suspensa
- **GIVEN** um profissional com access token válido cuja conta foi suspensa
- **WHEN** ele chama uma rota de pacientes
- **THEN** a resposta é 401 e nenhum dado é lido
