# dev-environment Specification

## Purpose

Permitir que qualquer pessoa suba o SaudIA localmente de forma reproduzível, com um comando, e execute testes, linters e migrações por comandos padronizados, sem expor segredos.

## Requirements

### Requirement: Subida local com um comando
O sistema SHALL subir o backend e o PostgreSQL localmente com `docker compose up`, com o backend aguardando o banco ficar pronto antes de aceitar requisições.

#### Scenario: Subida a partir de um clone limpo
- **GIVEN** um clone do repositório com o arquivo `.env` criado a partir de `.env.example` e o Docker instalado
- **WHEN** o desenvolvedor executa `docker compose up`
- **THEN** o PostgreSQL e o backend sobem e `GET /health` responde 200

#### Scenario: Banco ainda não pronto
- **GIVEN** que o contêiner do PostgreSQL ainda está inicializando
- **WHEN** o backend é iniciado pelo Compose
- **THEN** o backend só inicia depois que o banco sinaliza estar saudável

### Requirement: Comandos padronizados no Makefile
O sistema SHALL oferecer os alvos `make test`, `make lint` e `make migrate`, cada um retornando código de saída diferente de zero quando falhar.

#### Scenario: Testes bem-sucedidos
- **GIVEN** o ambiente configurado e todos os testes passando
- **WHEN** o desenvolvedor executa `make test`
- **THEN** os testes do backend e do frontend são executados e o comando termina com código 0

#### Scenario: Lint com falha
- **GIVEN** um arquivo Python com violação de Ruff
- **WHEN** o desenvolvedor executa `make lint`
- **THEN** o comando exibe a violação e termina com código diferente de zero

#### Scenario: Migração
- **GIVEN** o PostgreSQL em execução
- **WHEN** o desenvolvedor executa `make migrate`
- **THEN** as migrações pendentes são aplicadas ao banco

### Requirement: Segredos fora do repositório
O sistema SHALL ler credenciais do arquivo `.env` ignorado pelo Git e SHALL fornecer `.env.example` versionado, contendo somente nomes de variáveis e valores de exemplo não secretos.

#### Scenario: Arquivo de ambiente ignorado
- **GIVEN** um arquivo `.env` com valores locais
- **WHEN** o desenvolvedor executa `git status`
- **THEN** o `.env` não aparece como arquivo a ser versionado

#### Scenario: Exemplo sem segredo
- **GIVEN** o arquivo `.env.example` versionado
- **WHEN** seu conteúdo é inspecionado
- **THEN** ele não contém chaves de API, senhas reais nem dados de paciente

### Requirement: Dados do banco persistentes localmente
O sistema SHALL manter os dados do PostgreSQL local em um volume nomeado, preservando-os entre reinícios dos contêineres.

#### Scenario: Reinício dos contêineres
- **GIVEN** dados fictícios gravados no banco local
- **WHEN** os contêineres são parados e iniciados novamente
- **THEN** os dados continuam disponíveis
