# google-drive-connection Specification

## ADDED Requirements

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
