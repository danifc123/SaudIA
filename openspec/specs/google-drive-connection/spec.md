# google-drive-connection Specification

## Purpose

Permitir que o profissional conecte o próprio Google Drive em modo somente leitura, escolha a pasta dos pacientes e mantenha o índice atualizado em segundo plano, com o token protegido e a possibilidade de desconectar a qualquer momento.

## Requirements

### Requirement: Conexão por OAuth somente leitura
O sistema SHALL permitir que o profissional autenticado inicie a conexão com o Google Drive por OAuth 2.0, pedindo apenas o escopo de leitura `drive.readonly`, e SHALL concluir a conexão no retorno do Google identificando o profissional por um estado assinado, de curta duração e de uso único. O admin SHALL NOT usar esta função.

#### Scenario: Início da conexão
- **GIVEN** um profissional autenticado e a integração configurada
- **WHEN** ele pede para conectar o Drive
- **THEN** a resposta traz o endereço de autorização do Google com o escopo somente leitura, acesso offline e um estado assinado, e nenhum token é gravado ainda

#### Scenario: Retorno do Google com sucesso
- **GIVEN** um estado válido, emitido há pouco para o profissional
- **WHEN** o Google redireciona com um código que o sistema troca por token
- **THEN** a conexão do profissional fica "conectada" e o navegador é redirecionado para o endereço do frontend com o resultado

#### Scenario: Estado inválido, expirado ou reutilizado
- **WHEN** o retorno chega com estado adulterado, expirado ou já usado
- **THEN** nada é gravado e o navegador é redirecionado com resultado de erro, sem revelar o motivo

#### Scenario: Admin sem acesso
- **WHEN** o admin tenta iniciar a conexão
- **THEN** a resposta é 403

#### Scenario: Integração não configurada
- **GIVEN** que as credenciais do Google não estão configuradas no ambiente
- **WHEN** o profissional tenta conectar ou sincronizar
- **THEN** a resposta é 503 informando que a integração não está disponível

### Requirement: Token protegido
O sistema SHALL guardar o token de atualização do Google criptografado em repouso, SHALL manter o token de acesso apenas em memória durante a tarefa, e SHALL NOT expor nenhum token em resposta da API, log, mensagem de erro ou payload da fila.

#### Scenario: Token cifrado no banco
- **GIVEN** uma conexão feita com um token de atualização reconhecível
- **WHEN** a linha é lida diretamente no banco
- **THEN** o token não aparece em texto claro

#### Scenario: Token fora das respostas e dos logs
- **WHEN** o profissional consulta a conexão e a conexão, a sincronização e a desconexão são executadas
- **THEN** nenhuma resposta, log ou payload da fila contém o token

### Requirement: Escolha da pasta
O sistema SHALL permitir que o profissional liste as pastas do seu Drive e escolha uma como fonte dos pacientes, SHALL validar no Google que o identificador escolhido é uma pasta acessível e SHALL consultar somente essa pasta.

#### Scenario: Escolher pasta válida
- **GIVEN** uma conexão "conectada"
- **WHEN** o profissional escolhe uma pasta existente
- **THEN** a pasta fica gravada na conexão e passa a ser a fonte da sincronização

#### Scenario: Pasta inexistente ou que não é pasta
- **WHEN** o identificador informado não existe, não é acessível ou não é uma pasta
- **THEN** a resposta é 422 e a pasta anterior não muda

#### Scenario: Sem conexão
- **GIVEN** um profissional sem conexão
- **WHEN** ele tenta listar pastas ou escolher uma
- **THEN** a resposta é 409 pedindo para conectar o Drive

### Requirement: Sincronização em segundo plano
O sistema SHALL sincronizar a pasta escolhida por uma tarefa na fila, nunca na requisição, e SHALL aceitar no máximo uma sincronização pendente ou em andamento por profissional. A tarefa SHALL ler apenas metadados e SHALL NOT baixar o conteúdo dos arquivos.

#### Scenario: Sincronização aceita
- **GIVEN** uma conexão "conectada" com pasta escolhida
- **WHEN** o profissional pede a sincronização
- **THEN** a resposta é 202 com o identificador da tarefa, e a tarefa é enfileirada

#### Scenario: Sincronização já em andamento
- **GIVEN** uma sincronização pendente ou em andamento
- **WHEN** o profissional pede outra
- **THEN** a resposta é 409 e nenhuma nova tarefa é enfileirada

#### Scenario: Sem pasta escolhida
- **GIVEN** uma conexão sem pasta
- **WHEN** o profissional pede a sincronização
- **THEN** a resposta é 409 pedindo para escolher a pasta

#### Scenario: Só metadados
- **WHEN** a tarefa de sincronização roda
- **THEN** as chamadas ao Google pedem apenas a lista de arquivos da pasta e nunca o conteúdo de um arquivo

### Requirement: Falhas padronizadas da sincronização
O sistema SHALL registrar no estado da conexão o resultado da última sincronização com um código padronizado, sem mensagem livre do Google. Erros temporários (limite de uso ou indisponibilidade) SHALL ser repetidos pela fila, e erros permanentes SHALL encerrar a tarefa com o código.

#### Scenario: Sincronização bem-sucedida
- **WHEN** a tarefa termina sem erro
- **THEN** a conexão guarda a data da última sincronização e o estado de sucesso

#### Scenario: Autorização revogada
- **GIVEN** que o Google recusa o token de atualização (revogado ou expirado)
- **WHEN** a tarefa roda
- **THEN** a conexão passa a "precisa reconectar" com o código `drive_authorization_revoked`, sem novas tentativas

#### Scenario: Pasta apagada ou sem acesso
- **GIVEN** que a pasta escolhida não existe mais ou perdeu a permissão
- **WHEN** a tarefa roda
- **THEN** a conexão registra o código `drive_folder_not_found`, sem novas tentativas, e o índice anterior é mantido

#### Scenario: Pasta grande demais
- **GIVEN** que a pasta tem mais PDFs do que o limite suportado
- **WHEN** a tarefa roda
- **THEN** a conexão registra o código `drive_folder_too_large`, sem novas tentativas, e o índice anterior é mantido

#### Scenario: Erro temporário
- **GIVEN** que o Google responde com limite de uso ou indisponibilidade
- **WHEN** a tarefa roda com tentativas restantes
- **THEN** a tarefa é repetida pela fila e nada é gravado; ao esgotar as tentativas, a conexão registra o código `drive_rate_limit` ou `drive_unavailable`

### Requirement: Consulta e desconexão
O sistema SHALL permitir que o profissional consulte o estado da conexão (conectada, precisa reconectar, pasta, data e resultado da última sincronização, totais) e SHALL permitir desconectar a qualquer momento, revogando o token no Google, apagando a conexão e todo o índice de arquivos do profissional.

#### Scenario: Consultar o estado
- **WHEN** o profissional consulta a conexão
- **THEN** a resposta traz o estado, a pasta, a última sincronização, o código de erro se houver e os totais de arquivos, sem qualquer token

#### Scenario: Desconectar
- **GIVEN** uma conexão com arquivos indexados
- **WHEN** o profissional desconecta
- **THEN** o token é revogado no Google (se a revogação falhar, a desconexão local continua), a conexão e os arquivos indexados são apagados, e a consulta passa a mostrar "não conectado"

### Requirement: Isolamento da conexão entre profissionais
O sistema SHALL isolar a conexão, a pasta e o índice por RLS no banco e por filtro de dono na aplicação, de modo que um profissional nunca veja nem use a conexão de outro. O admin SHALL NOT acessar nenhuma conexão nem arquivo.

#### Scenario: Leitura direta no banco no contexto de outro dono
- **GIVEN** conexões de A e B e uma transação no contexto de A
- **WHEN** uma consulta sem filtro lê as tabelas da integração
- **THEN** o banco devolve somente as linhas de A

#### Scenario: Admin sem acesso
- **WHEN** o admin tenta consultar, sincronizar ou desconectar
- **THEN** a resposta é 403

### Requirement: Sem dado sensível em log
O sistema SHALL registrar nos logs da integração apenas identificadores, estado e códigos, e SHALL NOT gravar nomes de arquivo, nomes de paciente, tokens, códigos de autorização ou respostas do Google.

#### Scenario: Conexão e sincronização com e sem falha
- **GIVEN** arquivos com nomes reconhecíveis e um token reconhecível
- **WHEN** a conexão e a sincronização terminam com sucesso e, em outro caso, com falha
- **THEN** nenhum log, resposta de erro ou payload da fila contém esses textos

### Requirement: Leitura sob demanda do conteúdo de um arquivo
O sistema SHALL permitir que o módulo de laudos leia o conteúdo de um PDF do índice do próprio profissional, somente em memória e somente a pedido de uma geração, usando a conexão ativa dele, SHALL recusar arquivos que não estejam no índice do dono ou que passem do limite de tamanho informado antes de entregar o conteúdo, e SHALL NOT gravar o conteúdo em banco, disco ou log. A sincronização SHALL continuar lendo só metadados.

#### Scenario: Arquivo do próprio índice
- **GIVEN** uma conexão ativa e um arquivo no índice do profissional
- **WHEN** a geração pede o conteúdo do arquivo
- **THEN** o conteúdo é entregue só em memória e nada é gravado

#### Scenario: Arquivo de outro profissional ou fora do índice
- **WHEN** a geração pede o conteúdo de um arquivo que não está no índice do profissional
- **THEN** o pedido é recusado como arquivo inexistente, sem chamar o Google

#### Scenario: Arquivo acima do limite
- **GIVEN** um arquivo cujo tamanho passa do limite informado
- **WHEN** a geração pede o conteúdo
- **THEN** o pedido é recusado com o código de arquivo grande demais, sem baixar o conteúdo inteiro

#### Scenario: Conexão ausente ou revogada
- **GIVEN** que não há conexão ativa ou o Google recusa o token
- **WHEN** a geração pede o conteúdo
- **THEN** o pedido falha com o código de Drive desconectado, e uma autorização revogada marca a conexão como "precisa reconectar"

#### Scenario: Sem dado sensível em log
- **WHEN** a leitura de um arquivo termina com ou sem falha
- **THEN** nenhum registro de log contém o nome do arquivo, o conteúdo ou o token
