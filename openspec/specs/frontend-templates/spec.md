# frontend-templates Specification

## Purpose

Permitir que o profissional importe o PDF do seu modelo de laudo, acompanhe a extração, revise o essencial da estrutura (campos fixos e variáveis, texto dos blocos) e confirme o modelo, sem expor conteúdo do modelo fora da tela e sem acesso do admin.

## Requirements

### Requirement: Lista de modelos
O sistema SHALL exibir em `/modelos` os modelos do profissional com nome, estado (importando, em revisão, confirmado, falhou) e data de atualização, com estados de carregamento, de lista vazia com a ação de importar o primeiro modelo e de erro com opção de tentar de novo.

#### Scenario: Lista com modelos
- **GIVEN** um profissional com modelos em estados diferentes
- **WHEN** ele abre `/modelos`
- **THEN** a tabela mostra cada modelo com nome, estado em pt-BR e data

#### Scenario: Lista vazia
- **GIVEN** um profissional sem modelos
- **WHEN** ele abre `/modelos`
- **THEN** a tela mostra uma mensagem de lista vazia com a ação de importar o primeiro modelo

#### Scenario: Falha ao carregar
- **GIVEN** que a API responde com erro
- **WHEN** a lista é carregada
- **THEN** a tela mostra uma mensagem de erro genérica, sem conteúdo de modelo, e um botão para tentar de novo

### Requirement: Importação do PDF do modelo
O sistema SHALL oferecer em `/modelos/importar` um formulário com nome do modelo, arquivo PDF e uma declaração obrigatória de que o PDF não contém dado de paciente, SHALL recusar no navegador, antes de enviar, o arquivo que não seja PDF ou passe de 10 MB, e SHALL levar ao acompanhamento do modelo quando a API aceitar o envio.

#### Scenario: Envio aceito
- **GIVEN** um nome, um PDF válido e a declaração marcada
- **WHEN** o profissional envia
- **THEN** a API é chamada com o arquivo e o profissional é levado à tela do modelo com o estado "importando"

#### Scenario: Declaração não marcada
- **WHEN** o profissional tenta enviar sem marcar a declaração
- **THEN** o formulário mostra o erro e nada é enviado

#### Scenario: Arquivo inválido
- **WHEN** o profissional escolhe um arquivo que não é PDF ou que passa de 10 MB
- **THEN** o formulário mostra o motivo no campo do arquivo e nada é enviado

#### Scenario: Sem credencial de IA
- **GIVEN** que o profissional não cadastrou a credencial de IA
- **WHEN** a API recusa o envio com 409 por falta de credencial
- **THEN** o formulário avisa que é preciso cadastrar a credencial e oferece o caminho para `/configuracoes/ia`, mantendo o nome digitado

#### Scenario: Nome repetido
- **WHEN** a API responde 409 por já existir um modelo com o mesmo nome
- **THEN** o formulário pede outro nome e mantém o que foi digitado

#### Scenario: Erro de validação do servidor
- **WHEN** a API responde 422 com um motivo
- **THEN** o motivo aparece no formulário

### Requirement: Acompanhamento da importação
O sistema SHALL atualizar o estado do modelo automaticamente enquanto ele estiver "importando", SHALL parar de consultar quando o estado passar a "em revisão" ou "falhou", e SHALL mostrar, no estado "falhou", uma mensagem fixa em pt-BR correspondente ao código do erro, nunca texto livre do provedor.

#### Scenario: Importação conclui
- **GIVEN** um modelo "importando"
- **WHEN** a extração termina e o estado passa a "em revisão"
- **THEN** a tela mostra a revisão do modelo sem que o profissional recarregue a página

#### Scenario: Importação falha
- **GIVEN** um modelo cujo estado passou a "falhou" com um código de erro
- **WHEN** a tela é exibida
- **THEN** ela mostra a mensagem fixa do código e as ações reimportar ou enviar de novo

#### Scenario: Importação demorada
- **GIVEN** um modelo "importando" há mais de 5 minutos
- **WHEN** o tempo limite do acompanhamento automático passa
- **THEN** a tela para de consultar, avisa que a importação está demorando mais que o normal e oferece continuar acompanhando ou voltar à lista

#### Scenario: Reimportar
- **GIVEN** um modelo com o PDF original guardado
- **WHEN** o profissional escolhe reimportar
- **THEN** a API é chamada e a tela volta a acompanhar o estado "importando"

#### Scenario: Original apagado
- **WHEN** a API recusa a reimportação porque o original não existe mais
- **THEN** a tela orienta a enviar o modelo de novo

#### Scenario: Reimportação recusada por falta do original
- **GIVEN** uma lista que ainda oferece reimportar um modelo cujo original já foi apagado
- **WHEN** a API responde 409 à reimportação
- **THEN** o aviso orienta a enviar o modelo de novo e a lista é atualizada sem a ação de reimportar

### Requirement: Revisão dos campos fixos e variáveis
O sistema SHALL listar os campos do modelo em revisão ou confirmado com rótulo, tipo e se é fixo ou variável, SHALL permitir alternar cada campo entre fixo e variável, SHALL exigir o valor para campo fixo e a instrução para campo variável antes de salvar, e SHALL enviar a estrutura inteira ao salvar.

#### Scenario: Tornar um campo variável
- **GIVEN** um campo fixo
- **WHEN** o profissional o torna variável e informa a instrução para a IA
- **THEN** o campo passa a variável, o valor fixo deixa de ser enviado e a estrutura é salva

#### Scenario: Tornar um campo fixo
- **GIVEN** um campo variável
- **WHEN** o profissional o torna fixo e informa o valor
- **THEN** o campo passa a fixo e a estrutura é salva

#### Scenario: Campo sem valor ou instrução
- **WHEN** o profissional tenta salvar um campo fixo sem valor ou um variável sem instrução
- **THEN** o formulário mostra o erro no campo e nada é enviado

#### Scenario: Estrutura preservada
- **GIVEN** um modelo com tabelas, linhas, imagens, estilos e página
- **WHEN** o profissional altera um campo e salva
- **THEN** o conteúdo enviado mantém intactos os blocos, os estilos e a página que a tela não edita

### Requirement: Revisão do texto dos blocos
O sistema SHALL mostrar os blocos de título e de texto do modelo com os marcadores `{{campo}}` destacados, SHALL permitir editar o texto desses blocos, e SHALL exibir os demais tipos de bloco (tabela, linha, imagem, divisória) apenas como resumo somente leitura.

#### Scenario: Editar o texto de um bloco
- **GIVEN** um bloco de texto com um marcador de campo
- **WHEN** o profissional altera o texto e salva
- **THEN** a estrutura enviada traz o novo texto, com o marcador preservado

#### Scenario: Bloco não editável
- **WHEN** a estrutura contém uma tabela ou uma imagem
- **THEN** a tela mostra um resumo do bloco sem permitir editá-lo

#### Scenario: Estrutura recusada
- **WHEN** a API responde 422 ao salvar a estrutura
- **THEN** o motivo aparece na tela e o que foi digitado continua preenchido

### Requirement: Confirmação do modelo
O sistema SHALL permitir confirmar o modelo em revisão, SHALL avisar, antes de salvar uma edição em modelo confirmado, que ele voltará para revisão e precisará ser confirmado de novo, e SHALL mostrar a data da confirmação quando houver.

#### Scenario: Confirmar
- **GIVEN** um modelo em revisão
- **WHEN** o profissional escolhe confirmar
- **THEN** o modelo passa a confirmado, com a data, e o aviso não traz o nome do modelo

#### Scenario: Editar modelo confirmado
- **GIVEN** um modelo confirmado
- **WHEN** o profissional salva uma edição da estrutura
- **THEN** a tela avisou antes que o modelo voltaria para revisão e, depois de salvar, mostra o estado "em revisão"

### Requirement: PDF original e exclusão do modelo
O sistema SHALL oferecer baixar o PDF original enquanto ele existir, SHALL permitir apagar apenas o original sem apagar o modelo, e SHALL exigir uma confirmação para excluir definitivamente um modelo, informando que a estrutura e o PDF original serão apagados e que a ação não pode ser desfeita.

#### Scenario: Ver o original
- **GIVEN** um modelo com o original guardado
- **WHEN** o profissional escolhe ver o original
- **THEN** o PDF é aberto ou baixado sem ser guardado no armazenamento do navegador

#### Scenario: Excluir com confirmação
- **WHEN** o profissional escolhe excluir e confirma
- **THEN** o modelo some da lista e o aviso não traz o nome

#### Scenario: Cancelar a exclusão
- **WHEN** o profissional abre a confirmação e cancela
- **THEN** nenhuma requisição de exclusão é enviada

### Requirement: Acesso somente do profissional aos modelos
O sistema SHALL mostrar o item "Modelos" no menu e liberar as rotas `/modelos`, `/modelos/importar` e `/modelos/:id` somente ao papel `profissional`, SHALL exibir "acesso negado" ao admin que abrir essas rotas, e SHALL mostrar "modelo não encontrado" quando a API responder 404, sem diferenciar modelo inexistente de modelo de outro profissional.

#### Scenario: Menu do profissional
- **GIVEN** um usuário com o papel `profissional`
- **WHEN** a área autenticada é exibida
- **THEN** o menu mostra "Modelos"

#### Scenario: Admin sem acesso
- **GIVEN** um usuário com o papel `admin`
- **WHEN** ele abre `/modelos`
- **THEN** o menu não mostra "Modelos" e a tela exibe "acesso negado"

#### Scenario: Modelo inexistente ou de outro profissional
- **WHEN** a API responde 404 para `/modelos/:id`
- **THEN** a tela mostra "modelo não encontrado" com um caminho de volta à lista

### Requirement: Conteúdo do modelo fora de URL, aviso, console e armazenamento
O sistema MUST NOT incluir nome do modelo, nome do arquivo, texto da estrutura ou valor de campo em avisos, títulos de aba, console, relatório de erro, `localStorage`, `sessionStorage` nem em URL, SHALL identificar o modelo nas rotas apenas pelo identificador técnico, e SHALL manter os dados do servidor apenas em memória, descartados quando a sessão terminar.

#### Scenario: Avisos genéricos
- **WHEN** o profissional importa, salva, confirma, reimporta ou exclui um modelo
- **THEN** o aviso exibido diz apenas a ação concluída, sem nome do modelo ou do arquivo

#### Scenario: Nada no armazenamento
- **WHEN** o profissional usa a lista, a importação e a revisão
- **THEN** `localStorage` e `sessionStorage` não contêm nome, arquivo nem conteúdo do modelo

#### Scenario: Sem dados do usuário anterior
- **GIVEN** um profissional que saiu do sistema
- **WHEN** outro usuário entra no mesmo navegador
- **THEN** nenhum dado de modelo do usuário anterior é exibido
