# account-management Specification

## Purpose

Permitir que o admin do sistema crie e gerencie as contas dos profissionais sem acessar dados clínicos, e que o primeiro admin seja criado de forma segura por linha de comando.

## Requirements

### Requirement: Primeiro admin por linha de comando
O sistema SHALL oferecer um comando que cria o primeiro admin, pedindo a senha de forma interativa, e SHALL recusar a criação quando o e-mail já existir.

#### Scenario: Criação do admin
- **GIVEN** um banco sem o e-mail informado
- **WHEN** o comando de criação de admin é executado com e-mail, nome e senha válidos
- **THEN** uma conta ativa com papel admin é criada e a senha fica apenas em hash

#### Scenario: E-mail já existente
- **GIVEN** uma conta com o e-mail informado
- **WHEN** o comando é executado novamente com o mesmo e-mail
- **THEN** o comando falha com mensagem clara e nenhuma conta é alterada

#### Scenario: Senha fora da política
- **GIVEN** uma senha com menos de 12 caracteres
- **WHEN** o comando é executado
- **THEN** o comando falha e nenhuma conta é criada

### Requirement: Recuperação do acesso do admin por linha de comando
O sistema SHALL oferecer um comando que invalida o 2FA de um admin que perdeu o autenticador e os códigos de recuperação, forçando novo cadastro no próximo login e revogando as sessões, executável só por quem tem acesso ao servidor.

#### Scenario: Admin recupera o acesso
- **GIVEN** um admin com 2FA ativo que perdeu o autenticador e os códigos
- **WHEN** o operador executa o comando de redefinição de 2FA para o e-mail dele
- **THEN** o segredo e os códigos antigos são invalidados, as sessões são revogadas e o próximo login exige novo cadastro do 2FA

#### Scenario: E-mail inexistente
- **GIVEN** um e-mail sem conta
- **WHEN** o comando é executado
- **THEN** o comando falha com mensagem clara e nada é alterado

### Requirement: Admin cria contas de profissionais
O sistema SHALL permitir que um admin autenticado crie uma conta de profissional com e-mail, nome e senha temporária, marcando a conta para troca de senha e cadastro de 2FA no primeiro login.

#### Scenario: Criação bem-sucedida
- **GIVEN** um admin autenticado
- **WHEN** ele cria um profissional com dados válidos
- **THEN** a conta é criada ativa com papel profissional, a resposta não contém a senha nem o hash, e o primeiro login exige troca de senha e cadastro do 2FA

#### Scenario: E-mail duplicado
- **GIVEN** um e-mail já cadastrado, com qualquer combinação de maiúsculas e minúsculas
- **WHEN** o admin tenta criar outra conta com ele
- **THEN** a resposta é 409 e nenhuma conta é criada

#### Scenario: Profissional não cria contas
- **GIVEN** um profissional autenticado
- **WHEN** ele tenta criar uma conta
- **THEN** a resposta é 403

### Requirement: Suspender e reativar contas
O sistema SHALL permitir que o admin suspenda e reative contas de profissionais, sem excluí-las, e SHALL impedir que um admin suspenda a si mesmo.

#### Scenario: Suspensão
- **GIVEN** um profissional ativo
- **WHEN** o admin suspende a conta
- **THEN** o profissional não consegue mais fazer login nem usar tokens existentes

#### Scenario: Reativação
- **GIVEN** um profissional suspenso
- **WHEN** o admin reativa a conta
- **THEN** o profissional volta a conseguir fazer login

#### Scenario: Admin não suspende a si mesmo
- **GIVEN** um admin autenticado
- **WHEN** ele tenta suspender a própria conta
- **THEN** a resposta é 409 e a conta continua ativa

### Requirement: Redefinição de senha pelo admin
O sistema SHALL permitir que o admin defina uma nova senha temporária para um profissional, revogando as sessões ativas e exigindo a troca no próximo login.

#### Scenario: Senha redefinida
- **GIVEN** um profissional com sessões ativas
- **WHEN** o admin redefine a senha dele
- **THEN** a senha antiga deixa de valer, as sessões são revogadas e o próximo login exige trocar a senha

### Requirement: Listagem de contas sem dados clínicos
O sistema SHALL permitir que o admin liste e consulte contas mostrando apenas dados cadastrais e de status, e MUST NOT expor hash de senha, segredo 2FA, tokens ou qualquer dado clínico.

#### Scenario: Listagem pelo admin
- **GIVEN** um admin autenticado e contas existentes
- **WHEN** ele lista as contas
- **THEN** cada item traz identificador, e-mail, nome, papel, status e estado do 2FA, e nada além disso

### Requirement: Troca da própria senha
O sistema SHALL permitir que o usuário autenticado troque a própria senha informando a senha atual, e SHALL revogar as outras sessões ao concluir.

#### Scenario: Troca com senha atual correta
- **GIVEN** um usuário autenticado
- **WHEN** ele informa a senha atual correta e uma nova senha válida
- **THEN** a senha é trocada e as demais sessões são revogadas

#### Scenario: Senha atual incorreta
- **GIVEN** um usuário autenticado
- **WHEN** ele informa a senha atual errada
- **THEN** a resposta é 401 e a senha não muda
