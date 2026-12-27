# ui-library-components Specification

## Purpose

Descrever os componentes de UI que o SaudIA exige da `libPersonal` para o fluxo de 2FA, criados e publicados no repositório da lib antes de serem usados no sistema.

## Requirements

### Requirement: Componente QrCode
A `libPersonal` SHALL oferecer o componente `QrCode`, que desenha o texto recebido como um QR code em SVG gerado no próprio navegador, sem requisição de rede, com rótulo acessível em pt-BR configurável, e SHALL NOT enviar, registrar nem guardar o texto em lugar algum.

#### Scenario: Desenhar o QR
- **GIVEN** um texto, como uma URI `otpauth://`
- **WHEN** o componente é renderizado
- **THEN** ele exibe um SVG com papel de imagem e o rótulo acessível informado

#### Scenario: Mesmo texto, mesmo desenho
- **WHEN** o componente é renderizado duas vezes com o mesmo texto
- **THEN** os dois desenhos são idênticos

#### Scenario: Sem rede
- **WHEN** o componente é renderizado
- **THEN** nenhuma requisição de rede é feita

#### Scenario: Texto vazio ou longo demais
- **WHEN** o texto está vazio ou excede a capacidade do QR
- **THEN** o componente não desenha o QR e mostra uma mensagem de erro acessível, sem lançar exceção

### Requirement: Componente CodeInput
A `libPersonal` SHALL oferecer o componente `CodeInput`, um campo de código numérico de tamanho configurável (padrão 6), com foco automático opcional, `autocomplete="one-time-code"`, teclado numérico em celulares, aceitação de código colado e chamada de um aviso quando todos os dígitos forem preenchidos.

#### Scenario: Digitar o código
- **GIVEN** um `CodeInput` de 6 dígitos
- **WHEN** o usuário digita 6 números
- **THEN** o valor tem 6 dígitos e o aviso de "completo" é chamado uma vez com o valor

#### Scenario: Colar o código
- **WHEN** o usuário cola "123 456" ou "123456"
- **THEN** o campo fica com `123456` e o aviso de "completo" é chamado

#### Scenario: Ignorar o que não é dígito
- **WHEN** o usuário digita letras ou símbolos
- **THEN** eles não entram no valor

#### Scenario: Acessibilidade
- **WHEN** o componente é renderizado dentro de um `Field` com rótulo
- **THEN** o rótulo, a descrição e a mensagem de erro ficam ligados ao campo para leitores de tela

### Requirement: Publicação das mudanças da lib
A `libPersonal` SHALL publicar os dois componentes em uma tag SemVer nova (`v0.7.0`) com o `dist/` reconstruído e versionado, com testes, lint e checagem de tipos passando, e o SaudIA SHALL atualizar a versão fixada só depois dessa tag existir.

#### Scenario: Instalação pela tag
- **GIVEN** a tag `v0.7.0` publicada
- **WHEN** o frontend do SaudIA instala a lib por essa tag
- **THEN** `QrCode` e `CodeInput` podem ser importados do pacote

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
