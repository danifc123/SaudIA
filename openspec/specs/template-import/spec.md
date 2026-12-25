# template-import Specification

## Purpose

Permitir que o profissional importe o PDF do seu modelo de laudo e tenha a estrutura extraída pela IA em segundo plano, com o original protegido e sem que dado de paciente seja enviado por engano sem aviso e registro.

## Requirements

### Requirement: Envio do PDF do modelo
O sistema SHALL permitir que o profissional autenticado envie um PDF de modelo com nome e declaração de que o arquivo não contém dado de paciente, e SHALL responder de imediato com o modelo em estado "importando" e a tarefa de extração, sem processar o PDF na requisição. O admin SHALL NOT usar esta função.

#### Scenario: Envio aceito
- **GIVEN** um profissional com credencial de IA cadastrada
- **WHEN** ele envia um PDF válido, um nome e a declaração marcada
- **THEN** a resposta é 202 com o identificador do modelo e da tarefa, e o modelo fica "importando"

#### Scenario: Declaração ausente
- **WHEN** o profissional envia o PDF sem marcar a declaração de ausência de dado de paciente
- **THEN** a resposta é 422 e nada é gravado nem enfileirado

#### Scenario: Admin sem acesso
- **WHEN** o admin tenta enviar um PDF de modelo
- **THEN** a resposta é 403

### Requirement: Validação do arquivo enviado
O sistema SHALL aceitar apenas arquivos que sejam PDF de verdade, dentro do limite de tamanho e de páginas, e SHALL recusar com 422 qualquer outro conteúdo, mesmo que o nome ou o tipo informado diga PDF.

#### Scenario: Arquivo que não é PDF
- **WHEN** o profissional envia um arquivo cujo conteúdo não é um PDF, ainda que com extensão .pdf
- **THEN** a resposta é 422 e nada é gravado

#### Scenario: Arquivo acima do limite
- **WHEN** o PDF excede o tamanho máximo ou o número máximo de páginas
- **THEN** a resposta é 422 informando o limite, e nada é gravado

#### Scenario: Nome repetido
- **GIVEN** um modelo do profissional com um nome
- **WHEN** ele envia outro modelo com o mesmo nome (sem diferenciar maiúsculas)
- **THEN** a resposta é 409 e nada é gravado

### Requirement: Credencial de IA necessária
O sistema SHALL exigir que o profissional tenha uma credencial de IA cadastrada antes de aceitar a importação, e SHALL informar a ausência de forma clara.

#### Scenario: Sem credencial de IA
- **GIVEN** um profissional sem credencial de IA
- **WHEN** ele tenta importar um modelo
- **THEN** a resposta é 409 informando que é preciso cadastrar a credencial, e nada é gravado

### Requirement: PDF original criptografado
O sistema SHALL guardar o PDF original criptografado em repouso, acessível somente ao dono, e SHALL NOT guardar seu conteúdo em texto claro no banco, em log ou na fila.

#### Scenario: Original cifrado no banco
- **GIVEN** um modelo importado com um PDF de conteúdo reconhecível
- **WHEN** a linha é lida diretamente no banco
- **THEN** o conteúdo do PDF não aparece em texto claro

#### Scenario: Tarefa sem o conteúdo
- **WHEN** a tarefa de extração é enfileirada
- **THEN** o payload contém apenas o identificador do modelo

### Requirement: Extração da estrutura em segundo plano
O sistema SHALL extrair a estrutura do modelo por um executor na fila: converter as páginas do PDF em imagens, enviá-las ao provedor de IA do próprio profissional, validar a estrutura devolvida e gravá-la no modelo, que passa a "em revisão". A IA SHALL NOT receber nenhum dado além das páginas do modelo e das instruções de extração.

#### Scenario: Extração bem-sucedida
- **GIVEN** um modelo "importando" e um provedor que devolve uma estrutura válida
- **WHEN** o worker processa a tarefa
- **THEN** o modelo guarda a estrutura e passa a "em revisão", e só deixa de precisar de revisão quando o profissional o confirma

#### Scenario: Resposta inválida da IA
- **GIVEN** um provedor que devolve uma estrutura fora do formato
- **WHEN** o worker processa a tarefa e esgota as tentativas
- **THEN** o modelo passa a "falhou" com o código de resposta inválida

#### Scenario: Chave recusada pelo provedor
- **GIVEN** uma credencial cuja chave o provedor recusa
- **WHEN** o worker processa a tarefa
- **THEN** o modelo passa a "falhou" com o código de chave inválida, sem novas tentativas

#### Scenario: PDF ilegível
- **GIVEN** um PDF protegido ou corrompido que não pode ser convertido em imagens
- **WHEN** o worker processa a tarefa
- **THEN** o modelo passa a "falhou" com o código de PDF ilegível, sem novas tentativas

### Requirement: Consulta do andamento da importação
O sistema SHALL permitir que o dono acompanhe o estado do modelo (importando, em revisão, confirmado, falhou) e o código do erro quando houver, sem expor conteúdo de PDF nem mensagem livre do provedor.

#### Scenario: Acompanhamento
- **GIVEN** um modelo "importando"
- **WHEN** o dono consulta o modelo
- **THEN** a resposta traz o estado atual e, se falhou, apenas o código padronizado do erro

### Requirement: Sem conteúdo do modelo em log
O sistema SHALL registrar nos logs da importação apenas identificadores, estado e códigos, e SHALL NOT gravar texto do PDF, imagens, prompts, estrutura extraída ou respostas da IA.

#### Scenario: Importação com sucesso e com falha
- **GIVEN** um PDF e uma resposta da IA com textos reconhecíveis
- **WHEN** a importação termina com sucesso e, em outro caso, com falha
- **THEN** nenhum log, resposta de erro ou payload da fila contém esses textos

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
