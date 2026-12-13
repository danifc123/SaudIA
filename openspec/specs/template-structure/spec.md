# template-structure Specification

## Purpose

Definir o formato único e versionado em que o modelo de laudo é guardado (página, estilos, blocos e campos fixos e variáveis), para que a extração por IA, a revisão e a futura geração de laudos usem a mesma estrutura.

## Requirements

### Requirement: Estrutura versionada do modelo
O sistema SHALL guardar cada modelo como uma estrutura com número de versão do formato, contendo as definições de página, os estilos (fontes e cores), a lista ordenada de blocos e a lista de campos, e SHALL recusar estrutura de versão desconhecida ou fora do formato.

#### Scenario: Estrutura válida
- **WHEN** uma estrutura com página, estilos, blocos e campos coerentes é gravada
- **THEN** o sistema a aceita e a devolve igual na consulta

#### Scenario: Versão desconhecida
- **WHEN** a estrutura informa uma versão de formato que o sistema não conhece
- **THEN** o sistema recusa com erro de estrutura inválida

### Requirement: Tipos de bloco
O sistema SHALL representar o conteúdo do modelo em blocos ordenados dos tipos título, texto, tabela, imagem (como o logo) e linha divisória, cada um com identificador único dentro do modelo e estilo próprio. Os blocos de texto e de tabela SHALL poder referenciar campos pelo identificador.

#### Scenario: Bloco de texto com campo
- **GIVEN** um campo com identificador "avaliacao_geral"
- **WHEN** um bloco de texto o referencia
- **THEN** a estrutura é aceita

#### Scenario: Referência a campo inexistente
- **WHEN** um bloco referencia um campo que não existe na lista de campos
- **THEN** o sistema recusa a estrutura com erro apontando o identificador do campo

#### Scenario: Identificador de bloco repetido
- **WHEN** dois blocos têm o mesmo identificador
- **THEN** o sistema recusa a estrutura

### Requirement: Campos fixos e variáveis
O sistema SHALL representar cada campo como fixo (texto que é sempre o mesmo, com o valor guardado no modelo) ou variável (preenchido por paciente, com rótulo, tipo e instrução para a IA preencher), e SHALL exigir o valor nos campos fixos e a instrução nos campos variáveis.

#### Scenario: Campo fixo sem valor
- **WHEN** um campo fixo não traz o valor
- **THEN** o sistema recusa a estrutura

#### Scenario: Campo variável sem instrução
- **WHEN** um campo variável não traz a instrução de preenchimento
- **THEN** o sistema recusa a estrutura

#### Scenario: Valor de exemplo de paciente
- **WHEN** um campo variável traz um valor preenchido em vez de instrução
- **THEN** o sistema ignora o valor e guarda só a instrução, para que nenhum dado de exemplo vire dado do modelo

### Requirement: Limites da estrutura
O sistema SHALL limitar o tamanho da estrutura (número de blocos, de campos e de caracteres por texto) para impedir estruturas desproporcionais vindas da IA ou da edição.

#### Scenario: Estrutura acima do limite
- **WHEN** a estrutura excede o número máximo de blocos ou de campos
- **THEN** o sistema a recusa com erro de estrutura inválida
