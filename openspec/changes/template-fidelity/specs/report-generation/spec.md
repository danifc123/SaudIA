# Spec Delta

## ADDED Requirements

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
