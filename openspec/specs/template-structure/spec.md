# template-structure Specification

## Purpose

Definir o formato único e versionado em que o modelo de laudo é guardado (página, estilos, blocos e campos fixos e variáveis), para que a extração por IA, a revisão e a futura geração de laudos usem a mesma estrutura.

## Requirements

### Requirement: Estrutura versionada do modelo
O sistema SHALL guardar cada modelo como uma estrutura com número de versão do formato (1 ou 2), contendo as definições de página, os estilos (fontes e cores), a lista ordenada de blocos e a lista de campos, SHALL aceitar sem alteração as estruturas já gravadas na versão 1, e SHALL recusar estrutura de versão desconhecida ou fora do formato.

#### Scenario: Estrutura válida
- **WHEN** uma estrutura com página, estilos, blocos e campos coerentes é gravada
- **THEN** o sistema a aceita e a devolve igual na consulta

#### Scenario: Versão desconhecida
- **WHEN** a estrutura informa uma versão de formato que o sistema não conhece
- **THEN** o sistema recusa com erro de estrutura inválida

#### Scenario: Estrutura antiga na versão 1
- **GIVEN** um modelo gravado antes da versão 2, sem nenhuma propriedade visual nova
- **WHEN** o sistema o lê e o valida
- **THEN** a estrutura é aceita e devolvida igual, sem exigir campos novos

### Requirement: Tipos de bloco
O sistema SHALL representar o conteúdo do modelo em blocos ordenados dos tipos título, texto, tabela, imagem (como o logo), linha divisória e linha de células lado a lado, cada um com identificador único dentro do modelo (inclusive os blocos dentro de células, do cabeçalho e do rodapé) e estilo próprio. Os blocos de texto e de tabela SHALL poder referenciar campos pelo identificador.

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

#### Scenario: Identificador repetido dentro de uma célula
- **WHEN** um bloco dentro de uma célula, do cabeçalho ou do rodapé repete o identificador de outro bloco do modelo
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
O sistema SHALL limitar o tamanho da estrutura (número de blocos, contando os de dentro de células, do cabeçalho e do rodapé; número de campos; e caracteres por texto) para impedir estruturas desproporcionais vindas da IA ou da edição.

#### Scenario: Estrutura acima do limite
- **WHEN** a estrutura excede o número máximo de blocos ou de campos
- **THEN** o sistema a recusa com erro de estrutura inválida

#### Scenario: Blocos aninhados contam no limite
- **WHEN** a soma dos blocos do corpo, das células, do cabeçalho e do rodapé excede o máximo de blocos
- **THEN** o sistema recusa a estrutura

### Requirement: Estilo visual dos blocos
O sistema SHALL permitir que cada bloco declare espaçamento antes e depois, cor de fundo, borda (cor, espessura e lados) e preenchimento interno, todos opcionais, SHALL validar cores como hexadecimal de seis dígitos e medidas dentro de limites, e SHALL recusar valores fora do formato.

#### Scenario: Bloco com fundo e borda
- **WHEN** um bloco de texto declara fundo "#EEF2F7" e borda inferior de 0,5 pt
- **THEN** a estrutura é aceita e devolvida com esses valores

#### Scenario: Cor ou medida inválida
- **WHEN** um bloco declara a cor "azul" ou um espaçamento negativo
- **THEN** o sistema recusa a estrutura

### Requirement: Estilo de tabela e de divisória
O sistema SHALL permitir que a tabela declare fundo e fonte do cabeçalho, linhas de grade, cor de listras, pesos de largura e alinhamento por coluna, e que a divisória declare cor e espessura, e SHALL recusar pesos ou alinhamentos que não tenham uma entrada por coluna.

#### Scenario: Tabela estilizada
- **GIVEN** uma tabela com três colunas
- **WHEN** a estrutura declara fundo do cabeçalho, grade e três pesos de largura
- **THEN** a estrutura é aceita

#### Scenario: Pesos em número diferente das colunas
- **GIVEN** uma tabela com três colunas
- **WHEN** a estrutura declara dois pesos de largura
- **THEN** o sistema recusa a estrutura

### Requirement: Cabeçalho e rodapé repetidos
O sistema SHALL permitir que a página declare blocos de cabeçalho e de rodapé repetidos nas páginas do laudo, SHALL permitir limitar o cabeçalho à primeira página, e SHALL aceitar os marcadores de número da página e de total de páginas somente dentro desses blocos.

#### Scenario: Rodapé com número de página
- **WHEN** o rodapé contém um texto com o marcador de número da página
- **THEN** a estrutura é aceita

#### Scenario: Marcador de página no corpo
- **WHEN** um bloco do corpo usa o marcador de número da página
- **THEN** o sistema recusa a estrutura, por ser referência a campo inexistente

### Requirement: Blocos em linha com células
O sistema SHALL permitir um bloco que organize de duas a três células lado a lado, cada uma com peso de largura, alinhamento vertical e blocos de título, texto, imagem ou divisória, e SHALL recusar linhas com menos de duas ou mais de três células e células que contenham tabela ou outra linha.

#### Scenario: Logo e dados da clínica lado a lado
- **WHEN** uma linha tem duas células, a primeira com um bloco de imagem e a segunda com dois blocos de texto
- **THEN** a estrutura é aceita

#### Scenario: Quantidade inválida de células
- **WHEN** uma linha declara uma célula ou quatro células
- **THEN** o sistema recusa a estrutura

#### Scenario: Tabela dentro de célula
- **WHEN** uma célula contém um bloco de tabela
- **THEN** o sistema recusa a estrutura

### Requirement: Imagem ligada a um arquivo guardado
O sistema SHALL permitir que o bloco de imagem aponte para uma imagem guardada do modelo por identificador, mantendo a posição, o tamanho e o alinhamento do bloco, e SHALL aceitar o bloco sem arquivo, que representa um espaço reservado.

#### Scenario: Bloco ligado a uma imagem
- **WHEN** um bloco de imagem declara o identificador de uma imagem guardada
- **THEN** a estrutura é aceita no formato

#### Scenario: Bloco sem arquivo
- **WHEN** um bloco de imagem não declara identificador
- **THEN** a estrutura é aceita e o bloco continua como espaço reservado
