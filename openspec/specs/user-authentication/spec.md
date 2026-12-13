# user-authentication Specification

## Purpose

Permitir que usuários se autentiquem por e-mail e senha e mantenham uma sessão segura por tokens de curta duração, revogável e resistente a tentativas de força bruta, sem revelar quais contas existem.

## Requirements

### Requirement: Login por e-mail e senha
O sistema SHALL autenticar um usuário ativo por e-mail e senha, comparando a senha com o hash armazenado, e SHALL responder com a mesma mensagem genérica quando o e-mail não existir ou a senha estiver errada.

#### Scenario: Credenciais válidas levam ao segundo fator
- **GIVEN** um usuário ativo, admin ou profissional, sem troca de senha pendente
- **WHEN** ele envia e-mail e senha corretos
- **THEN** a resposta é 200 e indica a próxima etapa (verificação ou cadastro do 2FA) com um token temporário, sem access nem refresh token

#### Scenario: Sessão só após concluir todas as etapas
- **GIVEN** um usuário que concluiu senha e segundo fator
- **WHEN** a última etapa é aceita
- **THEN** a resposta traz um access token e o refresh token entregue em cookie HttpOnly

#### Scenario: Senha incorreta
- **GIVEN** uma conta ativa existente
- **WHEN** o cliente envia a senha errada
- **THEN** a resposta é 401 com mensagem genérica de credenciais inválidas

#### Scenario: E-mail inexistente
- **GIVEN** um e-mail que não pertence a nenhuma conta
- **WHEN** o cliente tenta fazer login com ele
- **THEN** a resposta é 401 com a mesma mensagem e o mesmo formato do caso de senha incorreta

#### Scenario: Conta suspensa
- **GIVEN** uma conta suspensa pelo admin
- **WHEN** o titular envia e-mail e senha corretos
- **THEN** a resposta é 401 genérica e nenhum token é emitido

### Requirement: Armazenamento seguro de senhas
O sistema SHALL guardar senhas somente como hash com salt gerado por algoritmo de derivação de chave adequado a senhas, exigir no mínimo 12 caracteres e MUST NOT registrar ou devolver a senha em nenhum caso.

#### Scenario: Senha curta recusada
- **GIVEN** uma criação ou troca de senha
- **WHEN** a nova senha tem menos de 12 caracteres
- **THEN** a operação é recusada com 422 e a senha não é gravada

#### Scenario: Senha nunca em texto aberto
- **GIVEN** uma conta criada com senha fictícia
- **WHEN** o registro do usuário é lido diretamente do banco
- **THEN** o campo de senha contém apenas o hash e não a senha original

### Requirement: Troca obrigatória de senha no primeiro login
O sistema SHALL exigir a troca da senha temporária antes de qualquer outra etapa quando a conta estiver marcada para troca, e MUST NOT emitir access nem refresh token enquanto a troca não ocorrer.

#### Scenario: Primeiro login com senha temporária
- **GIVEN** uma conta criada pelo admin com senha temporária
- **WHEN** o titular envia e-mail e a senha temporária corretos
- **THEN** a resposta indica que a troca de senha é obrigatória e traz apenas um token temporário, sem access nem refresh token

#### Scenario: Troca concluída segue para o 2FA
- **GIVEN** um usuário com troca de senha pendente e token temporário válido
- **WHEN** ele envia uma nova senha válida
- **THEN** a senha é trocada, a marca de troca é removida e o fluxo segue para o cadastro do 2FA

### Requirement: Access token de curta duração
O sistema SHALL emitir access tokens JWT assinados, com identificador do usuário, papel e expiração curta, e SHALL recusar tokens expirados, adulterados ou de outro tipo.

#### Scenario: Token válido acessa rota protegida
- **GIVEN** um access token válido e não expirado
- **WHEN** o cliente chama uma rota protegida
- **THEN** a requisição é aceita com a identidade do usuário

#### Scenario: Token expirado ou adulterado
- **GIVEN** um access token expirado ou com a assinatura alterada
- **WHEN** o cliente chama uma rota protegida
- **THEN** a resposta é 401

#### Scenario: Conta suspensa após a emissão do token
- **GIVEN** um access token ainda válido de uma conta que foi suspensa depois
- **WHEN** o cliente chama uma rota protegida
- **THEN** a resposta é 401

### Requirement: Refresh token com rotação
O sistema SHALL emitir um refresh token opaco guardado somente em hash, entregue em cookie HttpOnly, e SHALL trocá-lo por um novo a cada uso, invalidando o anterior.

#### Scenario: Renovação bem-sucedida
- **GIVEN** um refresh token válido
- **WHEN** o cliente solicita a renovação
- **THEN** recebe um novo access token e um novo refresh token, e o anterior deixa de valer

#### Scenario: Reuso de refresh token já trocado
- **GIVEN** um refresh token que já foi trocado
- **WHEN** ele é apresentado novamente
- **THEN** a resposta é 401 e todos os refresh tokens daquela sessão são revogados

#### Scenario: Atributos do cookie
- **GIVEN** a emissão de um refresh token
- **WHEN** a resposta é enviada
- **THEN** o cookie é HttpOnly, SameSite Strict e Secure quando o ambiente é de produção

### Requirement: Logout e revogação de sessão
O sistema SHALL revogar o refresh token da sessão no logout e SHALL revogar todas as sessões de uma conta quando ela for suspensa ou tiver a senha redefinida.

#### Scenario: Logout
- **GIVEN** uma sessão ativa
- **WHEN** o usuário faz logout
- **THEN** o refresh token é revogado e não pode mais ser usado

#### Scenario: Suspensão revoga sessões
- **GIVEN** um usuário com sessões ativas
- **WHEN** o admin suspende a conta
- **THEN** todos os refresh tokens do usuário são revogados

### Requirement: Proteção contra força bruta
O sistema SHALL bloquear temporariamente o login de uma conta após 5 falhas consecutivas e MUST NOT revelar o bloqueio de forma que permita descobrir quais e-mails existem.

#### Scenario: Bloqueio após falhas consecutivas
- **GIVEN** uma conta com 5 tentativas de login falhas seguidas
- **WHEN** o titular tenta entrar, mesmo com a senha correta, durante o período de bloqueio
- **THEN** a resposta é 401 genérica e nenhum token é emitido

#### Scenario: Contador zera após sucesso
- **GIVEN** uma conta com 3 falhas consecutivas
- **WHEN** o titular entra com a senha correta
- **THEN** o login funciona e o contador de falhas volta a zero

### Requirement: Nada sensível em log
O sistema MUST NOT registrar em log senhas, tokens, códigos 2FA, segredos ou o corpo de requisições de autenticação, e SHALL registrar apenas eventos de segurança com identificador do usuário e resultado.

#### Scenario: Login registrado sem segredos
- **GIVEN** um login com senha fictícia
- **WHEN** a requisição termina
- **THEN** os logs não contêm a senha, o access token nem o refresh token
