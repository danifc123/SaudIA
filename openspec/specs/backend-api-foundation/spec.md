# backend-api-foundation Specification

## Purpose

Define a base do backend do SaudIA: uma API que sobe a partir de configuração por ambiente, conversa com o PostgreSQL, versiona o esquema por migrações e informa sua própria saúde, sem tratar dados clínicos.

## Requirements

### Requirement: Endpoint de saúde
O sistema SHALL expor `GET /health` que informa se a aplicação está no ar, sem exigir autenticação e sem retornar dados de paciente, segredos ou detalhes internos.

#### Scenario: Aplicação saudável
- **GIVEN** a API em execução e o banco acessível
- **WHEN** um cliente faz `GET /health`
- **THEN** a resposta tem status 200 e corpo JSON com `status` igual a `ok`

#### Scenario: Resposta sem informação sensível
- **GIVEN** a API em execução
- **WHEN** um cliente faz `GET /health`
- **THEN** o corpo da resposta contém apenas o estado do serviço, sem URLs de conexão, credenciais ou versões de dependências

### Requirement: Configuração por variáveis de ambiente
O sistema SHALL ler toda a configuração (incluindo a URL do banco) de variáveis de ambiente, sem valores secretos embutidos no código ou versionados.

#### Scenario: Configuração obrigatória ausente
- **GIVEN** que a variável de ambiente da URL do banco não está definida
- **WHEN** a aplicação é iniciada
- **THEN** a inicialização falha com uma mensagem que nomeia a variável ausente, sem exibir valores de outras variáveis

#### Scenario: Configuração válida
- **GIVEN** que todas as variáveis obrigatórias estão definidas
- **WHEN** a aplicação é iniciada
- **THEN** a aplicação carrega a configuração e fica pronta para receber requisições

### Requirement: Acesso ao banco de dados
O sistema SHALL abrir sessões com o PostgreSQL por uma camada única de acesso, e cada requisição SHALL receber uma sessão que é encerrada ao final.

#### Scenario: Sessão por requisição
- **GIVEN** a API conectada ao PostgreSQL
- **WHEN** uma requisição que usa o banco é concluída
- **THEN** a sessão utilizada é fechada e devolvida ao pool

#### Scenario: Banco indisponível
- **GIVEN** que o PostgreSQL está inacessível
- **WHEN** uma requisição tenta usar o banco
- **THEN** a API responde com erro 503 sem expor a URL de conexão ou credenciais na resposta

### Requirement: Migrações versionadas do esquema
O sistema SHALL gerenciar o esquema do banco por migrações versionadas e aplicáveis por comando, de forma repetível.

#### Scenario: Aplicar migrações em banco vazio
- **GIVEN** um banco PostgreSQL vazio
- **WHEN** o comando de migração é executado
- **THEN** o banco fica na revisão mais recente e a execução termina com sucesso

#### Scenario: Reaplicar migrações
- **GIVEN** um banco já na revisão mais recente
- **WHEN** o comando de migração é executado novamente
- **THEN** nada é alterado e a execução termina com sucesso

### Requirement: Logs sem conteúdo sensível
O sistema SHALL registrar em log somente metadados operacionais (método, rota, status, duração) e MUST NOT registrar corpo de requisição, dados de paciente, texto de laudo, prompts ou segredos.

#### Scenario: Requisição registrada
- **GIVEN** uma requisição com corpo contendo texto fictício
- **WHEN** a requisição é processada
- **THEN** o log contém método, rota e status, e não contém o corpo da requisição

#### Scenario: Requisição com parâmetros na URL
- **GIVEN** uma requisição cuja URL contém parâmetros com texto fictício
- **WHEN** a requisição é processada em execução real (contêiner)
- **THEN** o log registra somente o caminho, sem a query string, e o log de acesso padrão do servidor está desativado
