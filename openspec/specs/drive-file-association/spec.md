# drive-file-association Specification

## Purpose

Indexar os PDFs da pasta conectada e ligá-los aos pacientes do próprio profissional por uma regra fixa de nomes, deixando num lugar visível tudo o que não pôde ser identificado, sem nunca deixar a IA decidir o dono de um arquivo.

## Requirements

### Requirement: Índice de metadados dos PDFs da pasta
O sistema SHALL guardar, para cada PDF direto da pasta escolhida, apenas o identificador no Drive, o nome, o tipo, o tamanho e a data de modificação, SHALL ignorar subpastas e arquivos que não sejam PDF, e SHALL manter o índice igual ao da pasta a cada sincronização (acrescenta novos, atualiza alterados e remove os que sumiram).

#### Scenario: Indexar a pasta
- **GIVEN** uma pasta com PDFs, uma subpasta e um documento do Google Docs
- **WHEN** a sincronização termina
- **THEN** só os PDFs diretos ficam no índice, com os metadados e sem conteúdo

#### Scenario: Atualizar o índice
- **GIVEN** um índice anterior em que um arquivo foi renomeado, outro apagado e um novo foi adicionado no Drive
- **WHEN** a sincronização roda de novo
- **THEN** o nome novo é refletido, o apagado sai do índice e o novo entra, sem duplicar nenhum

### Requirement: Associação automática pela convenção de nome
O sistema SHALL ler o nome do arquivo no formato `Nome do Paciente - 0123.pdf`, em que o número de identificação é opcional (só vale como número a parte depois do último " - " formada apenas por dígitos), e SHALL associar o arquivo a um paciente ativo do mesmo profissional somente quando houver exatamente uma correspondência: com número, o nome (sem diferenciar maiúsculas) e o número iguais; sem número, o nome igual a um único paciente.

#### Scenario: Nome e número iguais
- **GIVEN** um paciente "Maria Exemplo" com número "0123" e um arquivo "Maria Exemplo - 0123.pdf"
- **WHEN** a sincronização roda
- **THEN** o arquivo fica associado a esse paciente

#### Scenario: Nome sem número e paciente único
- **GIVEN** um único paciente "João Teste" e um arquivo "joão teste.pdf"
- **WHEN** a sincronização roda
- **THEN** o arquivo fica associado a esse paciente

#### Scenario: Nome repetido sem número
- **GIVEN** dois pacientes com o nome "Ana Fictícia" e um arquivo "Ana Fictícia.pdf"
- **WHEN** a sincronização roda
- **THEN** o arquivo fica "não identificado" com o motivo de ambiguidade

#### Scenario: Paciente de outro profissional
- **GIVEN** um paciente com o nome do arquivo que pertence a outro profissional
- **WHEN** a sincronização de um profissional roda
- **THEN** o arquivo não é associado a esse paciente

### Requirement: Lista de não identificados
O sistema SHALL colocar na lista de não identificados todo arquivo que não siga a convenção ou não tenha exatamente um paciente correspondente, informando o motivo padronizado (nome fora do padrão, paciente não encontrado ou ambiguidade), e SHALL NOT adivinhar o dono por semelhança nem usar IA para isso.

#### Scenario: Nome fora do padrão
- **WHEN** a sincronização encontra um arquivo cujo nome não permite extrair um nome de paciente
- **THEN** o arquivo fica "não identificado" com o motivo de nome fora do padrão

#### Scenario: Paciente não encontrado
- **WHEN** nenhum paciente ativo do profissional tem o nome do arquivo
- **THEN** o arquivo fica "não identificado" com o motivo de paciente não encontrado

#### Scenario: Nome parecido, mas diferente
- **GIVEN** um paciente "Maria Exemplo" e um arquivo "Maria Exemplos.pdf"
- **WHEN** a sincronização roda
- **THEN** o arquivo fica "não identificado" e não é associado por semelhança

### Requirement: Associação manual
O sistema SHALL permitir que o profissional associe um arquivo a um paciente seu, ou desfaça a associação, e SHALL manter essa decisão nas sincronizações seguintes, sem a regra automática sobrescrevê-la.

#### Scenario: Associar manualmente
- **GIVEN** um arquivo "não identificado" e um paciente do mesmo profissional
- **WHEN** o profissional associa o arquivo ao paciente
- **THEN** o arquivo passa a identificado e a decisão fica marcada como manual

#### Scenario: Decisão manual preservada
- **GIVEN** um arquivo associado manualmente
- **WHEN** uma nova sincronização roda e a regra automática o associaria a outro paciente ou a ninguém
- **THEN** a associação manual continua como estava

#### Scenario: Paciente de outro profissional
- **WHEN** o profissional tenta associar um arquivo a um paciente que pertence a outro
- **THEN** a resposta é 404, igual à de um paciente inexistente, e nada muda

#### Scenario: Desfazer a associação
- **GIVEN** um arquivo associado a um paciente
- **WHEN** o profissional desfaz a associação
- **THEN** o arquivo volta a "não identificado" com o motivo de associação desfeita e a regra automática não o associa de novo nas próximas sincronizações

### Requirement: Consulta dos arquivos
O sistema SHALL permitir que o profissional liste os arquivos indexados com filtro por situação (identificados ou não identificados) e por paciente, com paginação, e SHALL mostrar o motivo nos não identificados.

#### Scenario: Listar não identificados
- **GIVEN** arquivos identificados e não identificados
- **WHEN** o profissional lista com o filtro de não identificados
- **THEN** a resposta traz só esses, cada um com o motivo, sem token nem conteúdo

#### Scenario: Listar os arquivos de um paciente
- **GIVEN** vários arquivos associados a pacientes diferentes
- **WHEN** o profissional lista com o filtro de um paciente
- **THEN** a resposta traz somente os arquivos desse paciente

### Requirement: Paciente removido ou arquivado
O sistema SHALL tratar como não identificado o arquivo cujo paciente foi excluído, e SHALL NOT associar automaticamente a pacientes arquivados.

#### Scenario: Paciente excluído
- **GIVEN** um arquivo associado a um paciente que depois é excluído
- **WHEN** o profissional lista os arquivos
- **THEN** o arquivo aparece como "não identificado" com o motivo de paciente não encontrado

#### Scenario: Paciente arquivado
- **GIVEN** um paciente arquivado com o nome do arquivo
- **WHEN** a sincronização roda
- **THEN** a regra automática não o associa a esse paciente

### Requirement: Isolamento dos arquivos entre profissionais
O sistema SHALL isolar os arquivos indexados por RLS no banco e por filtro de dono na aplicação, de modo que um profissional nunca liste, leia ou altere arquivos de outro, e SHALL responder 404, igual ao de um identificador inexistente, quando o arquivo pertence a outro. O admin SHALL NOT acessar nenhum arquivo.

#### Scenario: Acesso a arquivo de outro profissional
- **GIVEN** um arquivo indexado do profissional A
- **WHEN** o profissional B tenta associá-lo ou desfazer a associação
- **THEN** a resposta é 404, igual à de um identificador inexistente, e o arquivo não muda

#### Scenario: Listagem isolada
- **GIVEN** arquivos indexados dos profissionais A e B
- **WHEN** o profissional A lista os arquivos
- **THEN** a resposta traz somente os de A

#### Scenario: Admin sem acesso
- **WHEN** o admin tenta listar ou alterar arquivos
- **THEN** a resposta é 403
