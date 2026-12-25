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

### Requirement: Biblioteca de componentes com versão fixada
O sistema SHALL consumir os componentes de UI da `libPersonal` instalada por tag SemVer fixada no `package.json` do frontend, SHALL NOT criar componente de UI genérico dentro do sistema, e SHALL manter dentro de `src/` somente telas e composições específicas do SaudIA.

#### Scenario: Versão fixada
- **GIVEN** o `package.json` do frontend
- **WHEN** a dependência da `libPersonal` é lida
- **THEN** ela aponta para uma tag exata, sem faixa de versão

#### Scenario: Estilos e tema da lib carregados
- **GIVEN** a aplicação iniciada
- **WHEN** a página é renderizada
- **THEN** os estilos da lib estão aplicados e os textos fixos da interface estão em pt-BR

### Requirement: Chamadas à API pela mesma origem
O sistema SHALL chamar o backend por caminhos relativos iniciados em `/api`, e o servidor de desenvolvimento SHALL encaminhar `/api` ao backend, de modo que o navegador fale sempre com uma única origem e o cookie de refresh (`SameSite=Strict`) funcione sem CORS.

#### Scenario: Proxy de desenvolvimento
- **GIVEN** o servidor de desenvolvimento e o backend em execução
- **WHEN** a aplicação chama `/api/v1/auth/refresh`
- **THEN** a requisição chega ao backend sem erro de CORS

#### Scenario: Nenhum endereço do backend embutido
- **GIVEN** o build de produção gerado
- **WHEN** seus arquivos são inspecionados
- **THEN** não há URL absoluta do backend nem segredo embutido

### Requirement: Rotas por funcionalidade
O sistema SHALL organizar a navegação com um roteador, SHALL declarar as rotas de cada funcionalidade dentro da própria pasta em `src/features/` (o roteador da aplicação em `src/app/` apenas as agrega), e SHALL exibir uma página de "não encontrado" em pt-BR para caminho desconhecido.

#### Scenario: Caminho desconhecido
- **WHEN** o usuário abre um caminho que não existe
- **THEN** a aplicação mostra a página de "não encontrado" com um modo de voltar ao início
