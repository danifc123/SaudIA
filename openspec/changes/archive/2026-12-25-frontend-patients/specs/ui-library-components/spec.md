# Spec Delta

## ADDED Requirements

### Requirement: Componente Pagination
A `libPersonal` SHALL oferecer o componente `Pagination`, que mostra a página atual e ações "anterior" e "próxima" com rótulos acessíveis em pt-BR configuráveis, desabilita cada ação quando não há para onde ir (inclusive quando só se sabe que há ou não próxima página) e avisa a mudança de página por callback.

#### Scenario: Navegar entre páginas
- **GIVEN** um `Pagination` na página 2 com página anterior e próxima disponíveis
- **WHEN** o usuário aciona "próxima"
- **THEN** o callback é chamado com a página 3

#### Scenario: Primeira página
- **GIVEN** um `Pagination` na página 1
- **WHEN** ele é renderizado
- **THEN** a ação "anterior" está desabilitada

#### Scenario: Sem próxima página
- **GIVEN** um `Pagination` informado de que não há próxima página
- **WHEN** ele é renderizado
- **THEN** a ação "próxima" está desabilitada

#### Scenario: Acessibilidade
- **WHEN** o componente é renderizado
- **THEN** ele é uma região de navegação rotulada e a página atual é indicada a leitores de tela

### Requirement: Publicação do Pagination
A `libPersonal` SHALL publicar o `Pagination` em uma tag SemVer nova (`v0.8.0`) com o `dist/` reconstruído e versionado, com testes, lint e checagem de tipos passando, e o SaudIA SHALL atualizar a versão fixada só depois dessa tag existir.

#### Scenario: Instalação pela tag
- **GIVEN** a tag `v0.8.0` publicada
- **WHEN** o frontend do SaudIA instala a lib por essa tag
- **THEN** `Pagination` pode ser importado do pacote e a versão fixada no `package.json` é exata
