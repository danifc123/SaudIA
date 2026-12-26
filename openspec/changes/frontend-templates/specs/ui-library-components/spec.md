# Spec Delta

## ADDED Requirements

### Requirement: Componente FileInput
A `libPersonal` SHALL oferecer o componente `FileInput`, que permite escolher um arquivo, mostra o nome e o tamanho do arquivo escolhido, permite removê-lo, aceita restringir o tipo de arquivo, integra-se ao `Field` (rótulo, erro e `aria-describedby`) e avisa a escolha e a remoção por callback, com todos os rótulos em pt-BR configuráveis.

#### Scenario: Escolher um arquivo
- **GIVEN** um `FileInput` sem arquivo
- **WHEN** o usuário escolhe um arquivo
- **THEN** o callback é chamado com o arquivo e o nome e o tamanho aparecem

#### Scenario: Remover o arquivo
- **GIVEN** um `FileInput` com arquivo escolhido
- **WHEN** o usuário aciona "remover"
- **THEN** o callback é chamado sem arquivo e a escolha é limpa

#### Scenario: Dentro de um Field
- **GIVEN** um `FileInput` dentro de um `Field` com erro
- **WHEN** ele é renderizado
- **THEN** o erro fica associado ao controle e o controle é marcado como inválido

#### Scenario: Acessibilidade
- **WHEN** o componente é renderizado
- **THEN** ele pode ser usado só pelo teclado e tem nome acessível

### Requirement: Publicação do FileInput
A `libPersonal` SHALL publicar o `FileInput` em uma tag SemVer nova (`v0.9.0`) com o `dist/` reconstruído e versionado, com testes, lint e checagem de tipos passando, e o SaudIA SHALL atualizar a versão fixada só depois dessa tag existir.

#### Scenario: Instalação pela tag
- **GIVEN** a tag `v0.9.0` publicada
- **WHEN** o frontend do SaudIA instala a lib por essa tag
- **THEN** `FileInput` pode ser importado do pacote e a versão fixada no `package.json` é exata
