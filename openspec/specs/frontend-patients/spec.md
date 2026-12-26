# frontend-patients Specification

## Purpose

Permitir que o profissional gerencie seus pacientes pelo navegador: listar, buscar, cadastrar, editar, arquivar e excluir, sem expor dado pessoal fora da tela e sem acesso do admin.

## Requirements

### Requirement: Lista de pacientes
O sistema SHALL exibir em `/pacientes` uma tabela com nome, número de identificação, data de nascimento e situação de cada paciente do profissional, em ordem alfabética, com estados de carregamento, de lista vazia e de erro com opção de tentar de novo.

#### Scenario: Lista com pacientes
- **GIVEN** um profissional com pacientes ativos
- **WHEN** ele abre `/pacientes`
- **THEN** a tabela mostra os pacientes ativos com nome, número, nascimento e situação, em pt-BR

#### Scenario: Lista vazia
- **GIVEN** um profissional sem pacientes
- **WHEN** ele abre `/pacientes`
- **THEN** a tela mostra uma mensagem de lista vazia com a ação de cadastrar o primeiro paciente

#### Scenario: Falha ao carregar
- **GIVEN** que a API responde com erro
- **WHEN** a lista é carregada
- **THEN** a tela mostra uma mensagem de erro genérica, sem dado de paciente, e um botão para tentar de novo

### Requirement: Ativos e arquivados
O sistema SHALL oferecer um alternador entre as visões "Ativos" e "Arquivados", abrindo em "Ativos", e SHALL mostrar na visão "Arquivados" somente pacientes arquivados.

#### Scenario: Ver arquivados
- **GIVEN** um profissional com um paciente arquivado
- **WHEN** ele escolhe "Arquivados"
- **THEN** a tabela mostra somente os arquivados, identificados como tal

#### Scenario: Trocar de visão volta à primeira página
- **GIVEN** que o profissional está na terceira página de "Ativos"
- **WHEN** ele troca para "Arquivados"
- **THEN** a primeira página de "Arquivados" é exibida

### Requirement: Busca por nome
O sistema SHALL buscar pacientes por parte do nome no servidor, enviando a consulta cerca de 300 ms depois da última tecla, SHALL guardar o texto buscado apenas no estado da tela, e SHALL NOT colocá-lo na URL, no armazenamento do navegador, no título da aba ou no console.

#### Scenario: Digitar na busca
- **GIVEN** a lista de pacientes aberta
- **WHEN** o profissional digita parte de um nome e para de digitar
- **THEN** uma única consulta é enviada e a tabela mostra só os pacientes cujo nome contém o texto

#### Scenario: Digitação contínua
- **WHEN** o profissional digita várias letras em sequência rápida
- **THEN** não há uma consulta por tecla, apenas uma depois da pausa

#### Scenario: Busca fora da URL
- **WHEN** o profissional busca por um nome fictício
- **THEN** o endereço da página continua `/pacientes`, sem o texto buscado

#### Scenario: Nenhum resultado
- **WHEN** a busca não encontra ninguém
- **THEN** a tela mostra uma mensagem de "nenhum paciente encontrado" sem repetir o texto buscado

### Requirement: Paginação da lista
O sistema SHALL paginar a lista de 50 em 50, SHALL oferecer navegação entre páginas pelo componente `Pagination` da `libPersonal`, SHALL habilitar "próxima" somente quando houver mais pacientes, e SHALL voltar à primeira página quando a busca ou a visão mudar.

#### Scenario: Mais de uma página
- **GIVEN** um profissional com mais de 50 pacientes ativos
- **WHEN** ele abre a lista
- **THEN** 50 pacientes aparecem e a navegação permite ir à próxima página

#### Scenario: Última página
- **GIVEN** que a página atual tem 50 pacientes ou menos e nada além dela
- **WHEN** a lista é exibida
- **THEN** a ação "próxima" está desabilitada

#### Scenario: Nova busca volta ao início
- **GIVEN** que o profissional está na segunda página
- **WHEN** ele altera o texto da busca
- **THEN** a primeira página dos resultados é exibida

### Requirement: Cadastro de paciente
O sistema SHALL oferecer em `/pacientes/novo` um formulário com nome (obrigatório, até 200 caracteres), número de identificação (opcional, até 20) e data de nascimento (opcional, não futura), SHALL validar o nome antes de enviar, e ao salvar SHALL voltar à lista com um aviso de sucesso sem o nome do paciente.

#### Scenario: Cadastro com sucesso
- **GIVEN** o formulário de cadastro
- **WHEN** o profissional informa um nome fictício e salva
- **THEN** o paciente é criado, a lista é exibida com ele e o aviso diz apenas "Paciente cadastrado"

#### Scenario: Nome em branco
- **WHEN** o profissional tenta salvar com o nome vazio ou só com espaços
- **THEN** o formulário mostra o erro no campo do nome e nada é enviado

#### Scenario: Data futura
- **WHEN** o profissional informa uma data de nascimento futura
- **THEN** o formulário mostra o erro no campo e nada é enviado

### Requirement: Edição de paciente
O sistema SHALL oferecer em `/pacientes/:id` a edição de nome, número de identificação e data de nascimento do paciente, com os dados atuais já preenchidos, e SHALL mostrar "paciente não encontrado" quando a API responder 404, sem diferenciar paciente inexistente de paciente de outro profissional.

#### Scenario: Editar com sucesso
- **GIVEN** um paciente do profissional
- **WHEN** ele altera o nome e salva
- **THEN** os dados são atualizados, a lista reflete a mudança e o aviso não traz o nome

#### Scenario: Paciente inexistente ou de outro profissional
- **WHEN** o profissional abre `/pacientes/:id` com um identificador que a API devolve como 404
- **THEN** a tela mostra "paciente não encontrado" com um caminho de volta à lista

### Requirement: Erros do cadastro e da edição
O sistema SHALL, ao receber 409 por homônimo, orientar o profissional a informar o número de identificação para diferenciar os pacientes, SHALL mostrar o motivo de 422 no formulário, e SHALL manter os dados digitados em qualquer erro.

#### Scenario: Homônimo
- **GIVEN** um paciente fictício já cadastrado sem número de identificação
- **WHEN** o profissional cadastra outro com o mesmo nome e sem número
- **THEN** o formulário mostra que já existe paciente com esse nome e pede o número de identificação, mantendo o que foi digitado

#### Scenario: Erro de validação do servidor
- **WHEN** a API responde 422 com um motivo
- **THEN** o motivo aparece no formulário e os dados continuam preenchidos

### Requirement: Arquivar e desarquivar
O sistema SHALL permitir arquivar um paciente ativo e desarquivar um arquivado, pela tela de edição e pela lista, e SHALL atualizar a lista sem recarregar a página.

#### Scenario: Arquivar
- **GIVEN** um paciente ativo
- **WHEN** o profissional escolhe arquivar
- **THEN** o paciente sai de "Ativos", aparece em "Arquivados" e o aviso não traz o nome

#### Scenario: Desarquivar
- **GIVEN** um paciente arquivado
- **WHEN** o profissional escolhe desarquivar
- **THEN** o paciente volta a "Ativos"

### Requirement: Exclusão definitiva com confirmação
O sistema SHALL oferecer a exclusão definitiva somente para pacientes arquivados, SHALL exigir uma confirmação que informe que os laudos do paciente também serão apagados e que a ação não pode ser desfeita, e SHALL excluir apenas depois da confirmação.

#### Scenario: Excluir arquivado
- **GIVEN** um paciente arquivado
- **WHEN** o profissional escolhe excluir e confirma
- **THEN** o paciente deixa de existir, some da lista e o aviso não traz o nome

#### Scenario: Cancelar a exclusão
- **WHEN** o profissional abre a confirmação e cancela
- **THEN** nenhuma requisição de exclusão é enviada

#### Scenario: Paciente ativo sem exclusão
- **GIVEN** um paciente ativo
- **WHEN** a lista e a edição são exibidas
- **THEN** não há ação de excluir, apenas a de arquivar

### Requirement: Acesso somente do profissional
O sistema SHALL mostrar o item "Pacientes" no menu e liberar as rotas `/pacientes`, `/pacientes/novo` e `/pacientes/:id` somente ao papel `profissional`, SHALL exibir "acesso negado" ao admin que abrir essas rotas, e SHALL tratar o 403 da API como a regra de segurança.

#### Scenario: Menu do profissional
- **GIVEN** um usuário com o papel `profissional`
- **WHEN** a área autenticada é exibida
- **THEN** o menu mostra "Pacientes"

#### Scenario: Admin sem acesso
- **GIVEN** um usuário com o papel `admin`
- **WHEN** ele abre `/pacientes`
- **THEN** o menu não mostra "Pacientes" e a tela exibe "acesso negado"

#### Scenario: Sessão ausente
- **GIVEN** um visitante sem sessão
- **WHEN** ele abre `/pacientes`
- **THEN** ele é levado ao login e depois volta a `/pacientes`

### Requirement: Dado de paciente fora de URL, aviso, console e armazenamento
O sistema MUST NOT incluir nome, número de identificação ou data de nascimento de paciente em avisos, títulos de aba, console, relatório de erro, `localStorage`, `sessionStorage` nem em URL, e SHALL identificar o paciente nas rotas apenas pelo identificador técnico.

#### Scenario: Avisos genéricos
- **WHEN** o profissional cadastra, edita, arquiva ou exclui um paciente
- **THEN** o aviso exibido diz apenas a ação concluída, sem nome

#### Scenario: Título da aba
- **WHEN** a tela de edição de um paciente é exibida
- **THEN** o título da aba não contém o nome do paciente

#### Scenario: Nada no armazenamento
- **WHEN** o profissional usa a lista, a busca e os formulários
- **THEN** `localStorage` e `sessionStorage` não contêm dado de paciente

### Requirement: Cache de dados só em memória
O sistema SHALL manter os dados de pacientes buscados do servidor apenas em memória, SHALL atualizá-los após cadastrar, editar, arquivar, desarquivar ou excluir, e SHALL descartá-los quando a sessão terminar.

#### Scenario: Lista atualizada após mudança
- **GIVEN** a lista aberta
- **WHEN** o profissional cadastra um paciente
- **THEN** a lista exibida inclui o novo paciente sem recarregar a página

#### Scenario: Sem dados do usuário anterior
- **GIVEN** um profissional que saiu do sistema
- **WHEN** outro usuário entra no mesmo navegador
- **THEN** nenhum dado de paciente do usuário anterior é exibido
