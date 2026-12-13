# background-jobs Specification

## Purpose

Executar tarefas pesadas (importar PDF, ler o Drive, gerar laudo) em segundo plano, por uma fila persistente no PostgreSQL e um worker, sem prender a requisição e sem duplicar a execução.

## Requirements

### Requirement: Enfileiramento persistente
O sistema SHALL permitir que um módulo enfileire uma tarefa com tipo, dono e dados de entrada, gravando-a no banco no estado pendente, e SHALL retornar imediatamente um identificador sem executar a tarefa na requisição.

#### Scenario: Tarefa enfileirada
- **WHEN** um módulo enfileira uma tarefa do tipo "exemplo" para um profissional
- **THEN** a tarefa fica gravada como pendente e a chamada retorna o identificador sem esperar a execução

#### Scenario: Tarefa sobrevive a reinício
- **GIVEN** uma tarefa pendente
- **WHEN** o backend e o worker são reiniciados
- **THEN** a tarefa continua pendente e é executada depois

### Requirement: Execução pelo worker sem duplicidade
O sistema SHALL executar as tarefas em um processo worker separado do servidor web, que reserva cada tarefa de forma exclusiva, de modo que dois workers nunca executem a mesma tarefa ao mesmo tempo.

#### Scenario: Dois workers disputando a mesma tarefa
- **GIVEN** uma tarefa pendente e dois workers consultando a fila ao mesmo tempo
- **WHEN** ambos tentam reservá-la
- **THEN** apenas um a recebe e o outro segue para a próxima ou encontra a fila vazia

#### Scenario: Execução concluída
- **GIVEN** uma tarefa pendente com um executor registrado para o seu tipo
- **WHEN** o worker a processa com sucesso
- **THEN** a tarefa passa a concluída e guarda o resultado

#### Scenario: Tipo sem executor
- **WHEN** o worker reserva uma tarefa de um tipo sem executor registrado
- **THEN** a tarefa é marcada como falha com motivo padronizado e não bloqueia as demais

### Requirement: Tentativas e falhas
O sistema SHALL repetir uma tarefa que falhou por erro passível de nova tentativa, até um limite de tentativas, com espera crescente entre elas, e SHALL marcá-la como falha definitiva ao esgotar o limite ou diante de erro não repetível. O motivo da falha SHALL ser um código padronizado, nunca conteúdo clínico, prompt ou chave.

#### Scenario: Falha temporária seguida de sucesso
- **GIVEN** uma tarefa cujo executor falha com erro repetível na primeira tentativa
- **WHEN** o worker a processa novamente após a espera
- **THEN** a tarefa é concluída e registra o número de tentativas feitas

#### Scenario: Limite de tentativas esgotado
- **GIVEN** uma tarefa cujo executor sempre falha com erro repetível
- **WHEN** o limite de tentativas é atingido
- **THEN** a tarefa é marcada como falha definitiva com um código de motivo

#### Scenario: Erro não repetível
- **WHEN** o executor falha com erro não repetível
- **THEN** a tarefa é marcada como falha definitiva sem novas tentativas

#### Scenario: Worker interrompido durante a execução
- **GIVEN** uma tarefa reservada por um worker que parou de responder
- **WHEN** o prazo de reserva expira
- **THEN** a tarefa volta a ficar disponível para outro worker

### Requirement: Consulta do estado da tarefa pelo dono
O sistema SHALL permitir que o dono consulte o estado (pendente, em execução, concluída, falha) e o resultado da própria tarefa, e SHALL responder 404, igual ao de uma tarefa inexistente, quando o identificador pertence a outro profissional. O admin SHALL NOT consultar tarefas.

#### Scenario: Dono consulta a tarefa
- **GIVEN** uma tarefa do profissional A
- **WHEN** A consulta o identificador dela
- **THEN** a resposta traz o estado e o resultado

#### Scenario: Tarefa de outro profissional
- **GIVEN** uma tarefa do profissional A
- **WHEN** o profissional B consulta o identificador dela
- **THEN** a resposta é 404, idêntica à de um identificador inexistente

#### Scenario: Admin sem acesso
- **WHEN** o admin consulta uma tarefa
- **THEN** a resposta é 403

### Requirement: Isolamento da fila por RLS
O sistema SHALL manter RLS ativada e forçada na tabela de tarefas, permitindo que cada profissional enxergue e altere somente as suas, e SHALL permitir que o worker processe tarefas de qualquer dono apenas assumindo o contexto do dono de cada tarefa durante a execução.

#### Scenario: Leitura direta no banco no contexto de outro dono
- **GIVEN** tarefas dos profissionais A e B e uma transação no contexto de A
- **WHEN** uma consulta sem filtro lê toda a tabela de tarefas
- **THEN** o banco devolve somente as tarefas de A

#### Scenario: Executor roda no contexto do dono
- **GIVEN** uma tarefa do profissional A
- **WHEN** o worker a executa
- **THEN** o executor só consegue ler dados de A e nunca os de B

### Requirement: Dados de entrada sem conteúdo clínico em log
O sistema SHALL registrar nos logs da fila apenas identificador, tipo, estado e código de resultado, e SHALL NOT gravar em log os dados de entrada nem o resultado das tarefas.

#### Scenario: Log de uma tarefa com dados reconhecíveis
- **GIVEN** uma tarefa cujos dados de entrada contêm um texto reconhecível
- **WHEN** a tarefa é enfileirada, executada com sucesso e, em outro caso, falha
- **THEN** nenhum log contém esse texto
