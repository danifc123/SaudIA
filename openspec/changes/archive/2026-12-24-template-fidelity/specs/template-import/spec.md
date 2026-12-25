# Spec Delta

## ADDED Requirements

### Requirement: Pedido de extração na estrutura v2
O sistema SHALL pedir à IA que descreva o modelo na estrutura v2 (cores, bordas, espaçamentos, estilo de tabela, colunas, cabeçalho e rodapé), SHALL continuar enviando somente as páginas do modelo e as instruções de extração, e SHALL descartar qualquer identificador de imagem devolvido pela IA, porque só o sistema liga imagens a blocos.

#### Scenario: Resposta na estrutura v2
- **GIVEN** um modelo importando e uma IA simulada que devolve uma estrutura v2 válida com cabeçalho e uma linha de duas células
- **WHEN** a tarefa de importação roda
- **THEN** o modelo fica em revisão com essa estrutura

#### Scenario: IA inventa identificador de imagem
- **WHEN** a resposta da IA traz um identificador de imagem em um bloco de imagem
- **THEN** o sistema o descarta e o bloco fica sem arquivo até o sistema ligar a imagem extraída

#### Scenario: Nada além das páginas vai à IA
- **WHEN** a tarefa de importação chama o provedor
- **THEN** o pedido recebido traz somente as imagens das páginas e as instruções, sem nome de arquivo do profissional

### Requirement: Imagens extraídas do PDF original
O sistema SHALL extrair, na tarefa de importação, as imagens raster embutidas no PDF original (ignorando as muito pequenas e as que cobrem a página quase inteira), SHALL guardá-las cifradas como imagens do modelo com origem "extraída", e SHALL ligar cada uma a um bloco de imagem sem arquivo pela ordem de leitura. A extração SHALL ser feita só durante a importação, enquanto o original existe.

#### Scenario: Logo extraído e ligado
- **GIVEN** um PDF fictício com uma imagem no topo da primeira página e um bloco de imagem na estrutura devolvida
- **WHEN** a tarefa de importação termina
- **THEN** a imagem fica guardada como imagem do modelo e o bloco aponta para ela

#### Scenario: Imagem de página inteira
- **GIVEN** um PDF em que a única imagem cobre a página inteira
- **WHEN** a tarefa de importação termina
- **THEN** nenhuma imagem é guardada e o bloco de imagem continua sem arquivo

#### Scenario: Mais imagens do que blocos
- **GIVEN** um PDF com duas imagens e uma estrutura com um único bloco de imagem
- **WHEN** a tarefa de importação termina
- **THEN** só a primeira imagem, em ordem de leitura, é guardada e ligada

#### Scenario: Falha na extração não falha a importação
- **WHEN** a leitura das imagens do PDF falha
- **THEN** o modelo chega a "em revisão" com a estrutura, os blocos de imagem ficam sem arquivo e a falha é registrada só como código

#### Scenario: Sem conteúdo em log
- **WHEN** a extração das imagens roda com sucesso ou falha
- **THEN** nenhum registro de log contém bytes de imagem, texto do PDF ou a estrutura
