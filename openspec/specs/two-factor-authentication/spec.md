# two-factor-authentication Specification

## Purpose

Exigir um segundo fator por aplicativo autenticador (TOTP) de todos os usuários, admin e profissionais, com cadastro guiado, verificação em todo login e códigos de recuperação, para que dados de saúde não dependam apenas de senha.

## Requirements

### Requirement: 2FA obrigatório para todos os usuários
O sistema SHALL exigir o segundo fator de todo usuário, com papel admin ou profissional, e MUST NOT emitir access nem refresh token a quem não concluiu o 2FA no login.

#### Scenario: Usuário sem 2FA cadastrado
- **GIVEN** um profissional ou admin que ainda não cadastrou o 2FA
- **WHEN** ele envia e-mail e senha corretos
- **THEN** a resposta indica que o cadastro do 2FA é obrigatório e traz apenas um token temporário de cadastro, sem access nem refresh token

#### Scenario: Primeiro login do admin criado pela CLI
- **GIVEN** um admin recém-criado pelo comando de CLI
- **WHEN** ele envia e-mail e senha corretos
- **THEN** o cadastro do 2FA é exigido antes de qualquer token

#### Scenario: Usuário com 2FA cadastrado
- **GIVEN** um usuário com 2FA ativo
- **WHEN** ele envia e-mail e senha corretos
- **THEN** a resposta indica que falta o código do 2FA e traz apenas um token temporário de verificação, sem access nem refresh token

### Requirement: Cadastro do TOTP
O sistema SHALL gerar para o usuário um segredo TOTP e uma URI para QR code, e SHALL ativar o 2FA somente depois que o usuário confirmar um código válido gerado pelo aplicativo.

#### Scenario: Confirmação com código válido
- **GIVEN** um usuário com cadastro de 2FA iniciado
- **WHEN** ele envia um código TOTP válido
- **THEN** o 2FA é ativado, o login é concluído com os tokens e os códigos de recuperação são exibidos uma única vez

#### Scenario: Confirmação com código inválido
- **GIVEN** um usuário com cadastro de 2FA iniciado
- **WHEN** ele envia um código incorreto
- **THEN** a resposta é 401 e o 2FA continua inativo

#### Scenario: Segredo protegido em repouso
- **GIVEN** um 2FA ativado
- **WHEN** o registro é lido diretamente do banco
- **THEN** o segredo TOTP está criptografado e não aparece em texto aberto

### Requirement: Verificação do TOTP no login
O sistema SHALL validar o código TOTP informado no login dentro de uma janela de tolerância curta e SHALL recusar um código já usado em um passo de tempo anterior.

#### Scenario: Código válido conclui o login
- **GIVEN** um usuário com 2FA ativo e token temporário de verificação
- **WHEN** ele envia o código TOTP atual
- **THEN** o login é concluído e os tokens são emitidos

#### Scenario: Código reutilizado
- **GIVEN** um código TOTP que já foi aceito
- **WHEN** ele é enviado novamente dentro da mesma janela
- **THEN** a resposta é 401 e nenhum token é emitido

#### Scenario: Token temporário expirado
- **GIVEN** um token temporário de verificação expirado
- **WHEN** o cliente envia um código
- **THEN** a resposta é 401 e é preciso recomeçar o login

#### Scenario: Falhas repetidas no segundo fator
- **GIVEN** 5 códigos TOTP incorretos seguidos para a mesma conta
- **WHEN** o titular tenta de novo
- **THEN** a conta fica bloqueada temporariamente, como no login por senha

### Requirement: Códigos de recuperação
O sistema SHALL gerar 8 códigos de recuperação de uso único no cadastro do 2FA, guardá-los somente em hash e aceitar um deles no lugar do código TOTP.

#### Scenario: Recuperação com código válido
- **GIVEN** um usuário que perdeu o aplicativo autenticador e tem um código de recuperação não usado
- **WHEN** ele informa esse código na verificação
- **THEN** o login é concluído e aquele código deixa de valer

#### Scenario: Código de recuperação reutilizado
- **GIVEN** um código de recuperação já usado
- **WHEN** ele é enviado novamente
- **THEN** a resposta é 401

### Requirement: Redefinição do 2FA pelo admin
O sistema SHALL permitir que o admin invalide o 2FA de um profissional (o 2FA de um admin só se recupera pela CLI) que perdeu o aplicativo e os códigos de recuperação, forçando um novo cadastro no próximo login e revogando as sessões ativas.

#### Scenario: Admin redefine o 2FA
- **GIVEN** um profissional com 2FA ativo
- **WHEN** o admin redefine o 2FA dele
- **THEN** o segredo e os códigos de recuperação antigos são invalidados, as sessões são revogadas e o próximo login exige novo cadastro
