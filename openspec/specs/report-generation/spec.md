# report-generation Specification

## Purpose

Gerar o rascunho do laudo de um paciente a partir de um modelo confirmado: o profissional confirma os arquivos que serão usados, a tarefa em segundo plano lê só o texto deles, pseudonimiza, pede à IA apenas os campos variáveis e guarda o rascunho para revisão.

## Requirements

### Requirement: Criação do laudo com confirmação dos arquivos
O sistema SHALL criar um laudo somente a partir de um modelo **confirmado** do profissional e de um paciente dele, SHALL exigir a confirmação explícita da lista de arquivos (entre os arquivos do Drive associados àquele paciente, no máximo 10), e SHALL responder 202 com o laudo no estado "gerando" e a tarefa enfileirada. A geração SHALL rodar na fila, nunca na requisição.

#### Scenario: Laudo aceito
- **GIVEN** um modelo confirmado, um paciente com dois arquivos associados e a credencial de IA cadastrada
- **WHEN** o profissional cria o laudo confirmando os dois arquivos
- **THEN** a resposta é 202 com o identificador do laudo e da tarefa, e o laudo fica "gerando"

#### Scenario: Sem confirmação dos arquivos
- **WHEN** o profissional cria o laudo sem confirmar a lista de arquivos, com a lista vazia ou com mais de 10 arquivos
- **THEN** a resposta é 422 e nada é criado nem enfileirado

#### Scenario: Modelo não confirmado
- **GIVEN** um modelo em revisão, falho ou importando
- **WHEN** o profissional cria um laudo com ele
- **THEN** a resposta é 409 e nada é criado

#### Scenario: Arquivo que não é do paciente
- **WHEN** a lista inclui um arquivo associado a outro paciente, sem associação ou de outro profissional
- **THEN** a resposta é 422 (ou 404 igual ao inexistente quando o arquivo ou o paciente pertence a outro profissional) e nada é criado

#### Scenario: Sem credencial de IA
- **GIVEN** um profissional sem credencial de IA
- **WHEN** ele cria um laudo
- **THEN** a resposta é 409 pedindo para cadastrar a credencial, e nada é criado

### Requirement: Só texto, com limites e motivo de exclusão
O sistema SHALL ler dos arquivos confirmados apenas o **texto**, em memória, e SHALL excluir da geração, registrando o motivo no laudo, o arquivo sem texto, ilegível, acima de 10 MB ou 20 páginas, ausente do Drive ou do índice, recusado em definitivo pelo Drive, ou que ultrapasse 120 mil caracteres no total (arquivo a arquivo, na ordem confirmada, sem cortar um ao meio). O conteúdo baixado SHALL NOT ser gravado em banco, disco ou log.

#### Scenario: PDF escaneado
- **GIVEN** dois arquivos confirmados, um com texto e outro só com imagem
- **WHEN** a tarefa roda
- **THEN** o laudo é gerado só com o primeiro, e o segundo fica registrado como não usado com o motivo "sem texto"

#### Scenario: Arquivo recusado pelo Drive
- **GIVEN** dois arquivos confirmados e o Drive recusando em caráter permanente só o primeiro
- **WHEN** a tarefa roda
- **THEN** o laudo é gerado com o segundo, e o primeiro fica registrado como não usado com o motivo "indisponível"

#### Scenario: Nenhum arquivo utilizável
- **GIVEN** que todos os arquivos confirmados são excluídos pelos limites ou por falta de texto
- **WHEN** a tarefa roda
- **THEN** nada é enviado à IA e o laudo fica "falho" com o código `no_usable_files`

#### Scenario: Limite de texto
- **GIVEN** arquivos cujo texto somado passa do limite
- **WHEN** a tarefa roda
- **THEN** os arquivos que já cabem entram inteiros e os demais ficam registrados como não usados com o motivo de limite de texto

#### Scenario: Conteúdo não persiste
- **WHEN** a tarefa termina, com sucesso ou falha
- **THEN** nenhum texto nem byte dos arquivos baixados fica no banco, em disco ou em log

### Requirement: Preenchimento só dos campos variáveis
O sistema SHALL pedir à IA apenas os valores dos campos **variáveis** do modelo, a partir do texto pseudonimizado e das instruções de cada campo, SHALL completar os campos **fixos** com o valor do modelo, e SHALL NOT deixar a IA decidir layout, blocos ou campos novos. O envio SHALL usar somente texto (sem anexos), sem nomes de arquivo e sem identificadores do paciente. A IA SHALL ser orientada a devolver vazio quando a informação não estiver nos documentos, e o sistema SHALL NOT inventar valor.

#### Scenario: Campos preenchidos
- **GIVEN** um modelo com dois campos fixos e três variáveis, e documentos com a informação
- **WHEN** a tarefa roda e a IA responde
- **THEN** o laudo fica "rascunho" com os valores dos três campos variáveis restaurados e os fixos vindos do modelo

#### Scenario: Informação ausente
- **GIVEN** que um campo variável não tem informação nos documentos
- **WHEN** a IA devolve vazio para esse campo
- **THEN** o campo fica em branco no rascunho, sinalizado como não preenchido

#### Scenario: Nada identificável vai à IA
- **GIVEN** um paciente com nome, número e nascimento fictícios reconhecíveis nos documentos
- **WHEN** a tarefa roda com um provedor de IA simulado
- **THEN** o pedido recebido pelo provedor não contém nenhum desses valores, não traz anexos nem nomes de arquivo

#### Scenario: Pseudonimização falha
- **GIVEN** que, depois da troca, o nome do paciente ainda aparece no texto
- **WHEN** a tarefa roda
- **THEN** nada é enviado ao provedor e o laudo fica "falho" com o código `pseudonymization_failed`

### Requirement: Validação da resposta da IA
O sistema SHALL aceitar da IA apenas um objeto com valores para campos variáveis que existem no modelo, SHALL descartar chaves desconhecidas, SHALL recusar valores que não sigam o tipo do campo (data ou número inválidos) deixando o campo em branco, e SHALL tratar uma resposta que não seja um objeto válido como erro repetível da IA.

#### Scenario: Chave desconhecida
- **WHEN** a IA devolve um campo que não existe no modelo
- **THEN** a chave é descartada e os demais valores são mantidos

#### Scenario: Valor com tipo inválido
- **GIVEN** um campo do tipo data
- **WHEN** a IA devolve um texto que não é uma data
- **THEN** o campo fica em branco e sinalizado

#### Scenario: Resposta que não é um objeto
- **WHEN** a IA devolve algo que não é um objeto válido
- **THEN** a tarefa é repetida enquanto houver tentativas e, na última, o laudo fica "falho" com o código `ai_invalid_response`

### Requirement: Falhas padronizadas da geração
O sistema SHALL registrar no laudo uma falha com código padronizado (sem mensagem livre da IA ou do Google), SHALL repetir pela fila os erros temporários (limite de uso, indisponibilidade da IA ou do Drive) e SHALL encerrar com o código os erros permanentes, como credencial ausente (`credential_missing`), paciente indisponível (`patient_not_found`), chave recusada, Drive desconectado ou autorização revogada (`drive_not_connected`).

#### Scenario: Erro temporário
- **WHEN** a IA ou o Drive responde com limite de uso ou indisponibilidade e ainda há tentativas
- **THEN** a tarefa é repetida e o laudo continua "gerando"

#### Scenario: Erro permanente
- **WHEN** o provedor recusa a chave do profissional
- **THEN** o laudo fica "falho" com o código padronizado e a tarefa termina

#### Scenario: Drive desconectado
- **GIVEN** que o profissional desconectou o Drive ou o Google revogou a autorização depois de criar o laudo
- **WHEN** a tarefa roda
- **THEN** o laudo fica "falho" com o código `drive_not_connected`

### Requirement: Sem dado sensível em log
O sistema SHALL NOT gravar em log texto de arquivo, texto pseudonimizado, valor de campo, prompt, resposta da IA, nome de paciente, nome de arquivo ou chave de IA, e SHALL registrar apenas identificadores, estados e códigos.

#### Scenario: Geração com e sem falha
- **GIVEN** nomes, textos e valores fictícios reconhecíveis nos documentos e nas respostas
- **WHEN** a tarefa roda com sucesso e depois com falha
- **THEN** nenhum registro de log contém esses valores

### Requirement: Cópia das imagens do modelo no laudo
O sistema SHALL copiar para o laudo, na criação, as imagens que a estrutura do modelo usa, SHALL guardá-las cifradas e isoladas por dono, e SHALL mantê-las no laudo mesmo que o modelo ou a imagem sejam excluídos depois. As imagens SHALL ser excluídas junto com o laudo e com o paciente.

#### Scenario: Laudo criado com logo
- **GIVEN** um modelo confirmado cuja estrutura usa um logo guardado
- **WHEN** o profissional cria um laudo
- **THEN** o laudo passa a ter uma cópia cifrada desse logo

#### Scenario: Modelo excluído depois
- **GIVEN** um laudo criado de um modelo com logo
- **WHEN** o modelo é excluído
- **THEN** a cópia do logo continua no laudo

#### Scenario: Laudo ou paciente excluído
- **WHEN** o laudo é excluído, ou o paciente arquivado é excluído definitivamente
- **THEN** as imagens copiadas para o laudo são excluídas junto

#### Scenario: Modelo sem imagens
- **GIVEN** um modelo cuja estrutura não usa imagens guardadas
- **WHEN** o profissional cria um laudo
- **THEN** nenhuma imagem é copiada e a criação segue normalmente

### Requirement: Isolamento e proteção das imagens do laudo
O sistema SHALL garantir, por RLS no banco e por filtro de dono na aplicação, que nenhum profissional nem o admin alcance as imagens de laudo de outro, SHALL guardar o conteúdo cifrado e SHALL NOT gravar bytes de imagem em log.

#### Scenario: Leitura direta no banco no contexto de outro dono
- **GIVEN** a cópia de um logo no laudo do profissional A
- **WHEN** uma consulta roda no banco com o contexto do profissional B
- **THEN** a linha não é devolvida

#### Scenario: Conteúdo cifrado
- **GIVEN** a cópia de uma imagem com bytes reconhecíveis
- **WHEN** a coluna é lida diretamente no banco
- **THEN** os bytes não aparecem em claro

#### Scenario: Criação sem conteúdo em log
- **WHEN** um laudo é criado com cópia de imagens
- **THEN** nenhum registro de log contém bytes de imagem
