# frontend-foundation Specification

## Purpose

Fornecer a base do frontend do SaudIA: uma aplicação web em pt-BR que compila, roda em desenvolvimento e possui testes unitários, pronta para receber as funcionalidades das próximas fases.

## Requirements

### Requirement: Aplicação web inicial
O sistema SHALL fornecer uma aplicação web que inicia em modo de desenvolvimento e gera um build de produção sem erros, com o idioma da página definido como pt-BR.

#### Scenario: Servidor de desenvolvimento
- **GIVEN** as dependências do frontend instaladas
- **WHEN** o desenvolvedor inicia o servidor de desenvolvimento
- **THEN** a página inicial carrega no navegador sem erros no console

#### Scenario: Build de produção
- **GIVEN** as dependências do frontend instaladas
- **WHEN** o build de produção é executado
- **THEN** o build termina com sucesso e gera os arquivos estáticos

#### Scenario: Idioma da página
- **GIVEN** a página inicial carregada
- **WHEN** o documento HTML é inspecionado
- **THEN** o atributo de idioma é `pt-BR`

### Requirement: Testes unitários do frontend
O sistema SHALL executar testes unitários do frontend com Vitest, cobrindo ao menos o componente da página inicial.

#### Scenario: Componente inicial renderiza
- **GIVEN** o componente da página inicial
- **WHEN** ele é renderizado no teste
- **THEN** o título do sistema está visível

#### Scenario: Execução dos testes
- **GIVEN** os testes do frontend escritos
- **WHEN** o comando de testes do frontend é executado
- **THEN** todos passam e o comando termina com código 0

### Requirement: Organização por funcionalidade
O sistema SHALL organizar o código do frontend em `src/features/`, com uma pasta por funcionalidade nomeada em kebab-case, criada somente quando a funcionalidade existir.

#### Scenario: Nova funcionalidade
- **GIVEN** que uma funcionalidade nova é implementada
- **WHEN** seus arquivos são criados
- **THEN** eles ficam em uma pasta própria dentro de `src/features/`, em kebab-case

### Requirement: Nenhum dado sensível no navegador
O sistema MUST NOT embutir segredos, chaves de API ou dados de paciente no código ou no build do frontend.

#### Scenario: Build sem segredos
- **GIVEN** o build de produção gerado
- **WHEN** seus arquivos são inspecionados
- **THEN** não há chaves de API, senhas nem dados de paciente
