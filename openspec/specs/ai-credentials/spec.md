# ai-credentials Specification

## Purpose

Permitir que cada profissional cadastre a própria credencial de IA (provedor, modelo e chave), guardada de forma criptografada, isolada de outros usuários e nunca devolvida ao navegador.

## Requirements

### Requirement: Credencial de IA própria do profissional
O sistema SHALL permitir que o profissional autenticado cadastre, consulte, substitua e remova a sua credencial de IA, composta por provedor, modelo, endereço base opcional e chave de API, com no máximo uma credencial por profissional. O admin SHALL NOT acessar esses recursos.

#### Scenario: Cadastro da credencial
- **GIVEN** um profissional autenticado sem credencial
- **WHEN** ele cadastra provedor, modelo e chave válidos
- **THEN** a credencial é criada e a resposta traz provedor, modelo e a chave apenas mascarada

#### Scenario: Substituição da credencial
- **GIVEN** um profissional com credencial cadastrada
- **WHEN** ele envia nova chave ou novo modelo
- **THEN** a credencial é atualizada e a chave anterior deixa de existir

#### Scenario: Remoção da credencial
- **GIVEN** um profissional com credencial cadastrada
- **WHEN** ele remove a credencial
- **THEN** a chave é apagada e uma nova consulta informa que não há credencial

#### Scenario: Admin sem acesso
- **WHEN** o admin tenta cadastrar ou consultar uma credencial de IA
- **THEN** a resposta é 403

#### Scenario: Provedor ou endereço inválido
- **WHEN** o profissional envia provedor desconhecido, ou endereço base que não seja uma URL http(s) válida
- **THEN** a resposta é 422 e nada é gravado

### Requirement: Chave criptografada e nunca exposta
O sistema SHALL guardar a chave de API criptografada em repouso e SHALL NOT devolvê-la em nenhuma resposta da API, mostrando no máximo os últimos caracteres mascarados. A chave descriptografada SHALL existir apenas em memória, no momento da chamada ao provedor.

#### Scenario: Chave não aparece nas respostas
- **GIVEN** uma credencial cadastrada
- **WHEN** o profissional cadastra, consulta ou lista a credencial
- **THEN** nenhuma resposta contém a chave completa, apenas o sufixo mascarado

#### Scenario: Chave cifrada no banco
- **GIVEN** uma credencial cadastrada com uma chave reconhecível
- **WHEN** a linha é lida diretamente no banco
- **THEN** a chave não aparece em texto claro

#### Scenario: Chave fora dos logs
- **WHEN** a credencial é cadastrada, usada, falha ou é removida
- **THEN** nenhum log contém a chave

### Requirement: Isolamento da credencial entre profissionais
O sistema SHALL garantir, por RLS no banco e por filtro por dono na aplicação, que um profissional nunca leia, altere, remova ou use a credencial de outro.

#### Scenario: Consulta isolada
- **GIVEN** credenciais dos profissionais A e B
- **WHEN** o profissional A consulta a credencial
- **THEN** a resposta traz somente a de A

#### Scenario: Leitura direta no banco com outro contexto
- **GIVEN** credenciais de A e B e uma transação no contexto de A
- **WHEN** uma consulta sem filtro lê toda a tabela de credenciais
- **THEN** o banco devolve somente a linha de A

#### Scenario: Escrita em nome de outro dono recusada
- **WHEN** uma transação no contexto de A tenta inserir ou alterar uma credencial com dono B
- **THEN** o banco recusa a operação

### Requirement: Teste de conexão com o provedor
O sistema SHALL permitir que o profissional teste a própria credencial, enviando ao provedor uma chamada mínima sem nenhum dado clínico, e SHALL informar sucesso ou o motivo padronizado da falha sem expor a chave.

#### Scenario: Conexão válida
- **GIVEN** uma credencial cadastrada e um provedor que responde normalmente
- **WHEN** o profissional pede o teste
- **THEN** a resposta indica sucesso

#### Scenario: Chave recusada
- **GIVEN** uma credencial cuja chave o provedor recusa
- **WHEN** o profissional pede o teste
- **THEN** a resposta indica falha por chave inválida, sem revelar a chave

#### Scenario: Sem credencial
- **GIVEN** um profissional sem credencial
- **WHEN** ele pede o teste
- **THEN** a resposta é 404 informando que não há credencial cadastrada

### Requirement: Uso da credencial por outros módulos
O sistema SHALL disponibilizar, por um service público, o provedor já configurado para o profissional logado, de modo que outros módulos obtenham a IA sem acessar a tabela, o repository ou a chave. Se o profissional não tiver credencial, o service SHALL sinalizar a ausência com um erro claro.

#### Scenario: Módulo obtém o provedor do profissional
- **GIVEN** um profissional com credencial
- **WHEN** um módulo pede o provedor de IA para esse profissional
- **THEN** recebe um provedor pronto para uso, sem receber a chave

#### Scenario: Profissional sem credencial
- **GIVEN** um profissional sem credencial
- **WHEN** um módulo pede o provedor de IA
- **THEN** o service levanta o erro de credencial ausente

### Requirement: Respostas da credencial sem cache
O sistema SHALL enviar `Cache-Control: no-store` em todas as respostas da API da credencial de IA, inclusive nas de erro, para que nem a chave mascarada nem os dados da credencial fiquem guardados pelo navegador nem por intermediários.

#### Scenario: Consulta sem cache
- **GIVEN** um profissional autenticado com credencial cadastrada
- **WHEN** ele consulta a credencial
- **THEN** a resposta traz `Cache-Control: no-store`

#### Scenario: Erro sem cache
- **WHEN** a requisição falha com 401, 404 ou 422
- **THEN** a resposta também traz `Cache-Control: no-store`
