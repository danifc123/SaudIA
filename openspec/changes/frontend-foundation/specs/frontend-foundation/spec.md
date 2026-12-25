# Spec Delta

## ADDED Requirements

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
