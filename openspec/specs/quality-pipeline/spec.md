# quality-pipeline Specification

## Purpose

Garantir que lint, tipagem e testes rodem de forma automática e idêntica localmente e no CI, bloqueando regressões desde o primeiro commit e preservando as regras de teste do projeto.

## Requirements

### Requirement: Verificação automática a cada push
O sistema SHALL executar no GitHub Actions, a cada push e pull request, o lint, a checagem de tipos e os testes do backend e do frontend.

#### Scenario: Push com tudo válido
- **GIVEN** um commit sem violações de lint, com tipos corretos e testes passando
- **WHEN** o commit é enviado ao repositório
- **THEN** o workflow termina com sucesso

#### Scenario: Push com teste quebrado
- **GIVEN** um commit com ao menos um teste falhando
- **WHEN** o commit é enviado ao repositório
- **THEN** o workflow termina com falha e indica o teste que falhou

### Requirement: Lint e tipagem do backend
O sistema SHALL validar o código Python com Ruff (lint e formatação) e mypy, e MUST falhar quando houver violação ou erro de tipo.

#### Scenario: Erro de tipo
- **GIVEN** uma função Python com retorno incompatível com sua anotação
- **WHEN** a checagem de tipos é executada
- **THEN** a execução falha e aponta o arquivo e a linha

#### Scenario: Código formatado
- **GIVEN** código Python que segue as regras do Ruff
- **WHEN** o lint é executado
- **THEN** a execução termina com sucesso

### Requirement: Lint do frontend
O sistema SHALL validar o código TypeScript e React com ESLint e a checagem de tipos do TypeScript, e MUST falhar quando houver violação.

#### Scenario: Violação de lint no frontend
- **GIVEN** um arquivo do frontend com violação de ESLint
- **WHEN** o lint é executado
- **THEN** a execução falha e aponta a violação

### Requirement: Testes unitários e de integração separados
O sistema SHALL separar os testes do backend em unitários, sem dependências externas reais, e de integração, executados contra um PostgreSQL real em contêiner.

#### Scenario: Teste unitário sem banco
- **GIVEN** que o PostgreSQL não está em execução
- **WHEN** apenas os testes unitários são executados
- **THEN** eles passam sem tentar conectar ao banco

#### Scenario: Teste de integração com banco real
- **GIVEN** um PostgreSQL real disponível em contêiner
- **WHEN** os testes de integração são executados
- **THEN** eles se conectam ao banco real e verificam a conexão e as migrações

### Requirement: Somente dados fictícios nos testes
O sistema SHALL usar exclusivamente dados fictícios em testes, fixtures e exemplos, e MUST NOT incluir dado real de paciente.

#### Scenario: Fixture de exemplo
- **GIVEN** uma fixture que precisa de um nome de pessoa
- **WHEN** ela é escrita
- **THEN** o nome é claramente fictício (por exemplo, "Maria Exemplo")
