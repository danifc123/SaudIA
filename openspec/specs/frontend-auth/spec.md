# frontend-auth Specification

## Purpose

Permitir que o usuário entre no SaudIA pelo navegador com e-mail, senha e 2FA, mantendo a sessão de forma segura e liberando cada área só ao papel certo.

## Requirements

### Requirement: Login em etapas
O sistema SHALL conduzir o login pelas etapas que o backend indicar após a senha (`password_change_required`, `mfa_enrollment_required` ou `mfa_required`), SHALL guardar o token temporário só em memória durante o fluxo, e SHALL mostrar a mesma mensagem genérica para qualquer credencial inválida, sem dizer se o e-mail existe.

#### Scenario: Credenciais inválidas
- **GIVEN** a tela de login
- **WHEN** o usuário envia e-mail e senha que o backend recusa com 401
- **THEN** a tela mostra "Credenciais inválidas", sem distinguir e-mail de senha, e permanece no login

#### Scenario: Usuário com 2FA ativo
- **GIVEN** um usuário com 2FA cadastrado
- **WHEN** ele envia e-mail e senha corretos
- **THEN** a tela passa à verificação do código

#### Scenario: Primeiro acesso com senha temporária
- **GIVEN** uma conta com troca de senha pendente
- **WHEN** o titular envia e-mail e senha temporária corretos
- **THEN** a tela passa à troca da senha e, depois dela, ao cadastro do 2FA

#### Scenario: Token temporário expirado
- **GIVEN** uma etapa do login sem código (troca de senha ou início do cadastro do 2FA)
- **WHEN** o backend responde 401 por token temporário expirado ou inválido
- **THEN** a tela volta ao login com a mensagem de que o acesso deve ser reiniciado

#### Scenario: Voltar ao login com requisição em andamento
- **GIVEN** uma etapa com requisição em andamento
- **WHEN** o usuário volta ao login e a resposta chega depois
- **THEN** a resposta é descartada: nenhuma sessão é aberta e a tela continua no login

### Requirement: Troca obrigatória da senha
O sistema SHALL pedir a nova senha com confirmação, SHALL impedir o envio se as duas não forem iguais, SHALL exibir o motivo quando o backend recusar a senha por ser fraca (422), e SHALL NOT guardar nem registrar a senha.

#### Scenario: Confirmação diferente
- **WHEN** a nova senha e a confirmação são diferentes
- **THEN** o envio é bloqueado e a tela indica o erro no campo de confirmação

#### Scenario: Senha fraca
- **WHEN** o backend responde 422 com o motivo
- **THEN** a tela mostra o motivo recebido e mantém o usuário na etapa

### Requirement: Cadastro do 2FA
O sistema SHALL, na etapa de cadastro, iniciar o cadastro no backend, exibir a URI recebida como QR code (com o segredo em texto como alternativa), pedir o código gerado pelo aplicativo, e, ao confirmar, abrir a sessão e exibir uma única vez os códigos de recuperação com um aviso para guardá-los, só prosseguindo depois que o usuário confirmar que os guardou.

#### Scenario: QR e segredo exibidos
- **GIVEN** a etapa de cadastro do 2FA
- **WHEN** o backend devolve o segredo e a URI
- **THEN** a tela mostra o QR code da URI e o segredo em texto

#### Scenario: Código válido
- **WHEN** o usuário informa um código válido
- **THEN** a sessão é aberta e a tela mostra os códigos de recuperação com o aviso

#### Scenario: Códigos mostrados uma vez
- **GIVEN** o usuário que confirmou que guardou os códigos de recuperação
- **WHEN** ele segue adiante e depois volta a essa tela
- **THEN** o segredo, a URI e os códigos não estão mais disponíveis

#### Scenario: Código inválido
- **WHEN** o backend recusa o código informado
- **THEN** a tela mostra "Código inválido" e permite tentar de novo

### Requirement: Verificação do 2FA no login
O sistema SHALL pedir o código do aplicativo (6 dígitos) e SHALL oferecer a alternativa de informar um código de recuperação, abrindo a sessão quando o backend aceitar.

#### Scenario: Código do aplicativo
- **GIVEN** a etapa de verificação
- **WHEN** o usuário informa um código válido
- **THEN** a sessão é aberta e ele entra na área autenticada

#### Scenario: Código de recuperação
- **GIVEN** a etapa de verificação
- **WHEN** o usuário escolhe usar um código de recuperação e informa um válido
- **THEN** a sessão é aberta

#### Scenario: Código recusado
- **WHEN** o backend responde 401 ao código informado
- **THEN** a tela mostra "Código inválido", mantém a etapa e oferece "Voltar ao login" (o backend não distingue código errado de token temporário expirado, e o bloqueio por tentativas também volta como 401)

#### Scenario: Excesso de tentativas sinalizado com 429
- **WHEN** o backend passar a responder 429 por excesso de tentativas
- **THEN** a tela informa que o acesso foi bloqueado por um tempo e não reenvia sozinha

### Requirement: Sessão só em memória e renovação
O sistema SHALL manter o access token apenas em memória, SHALL NOT gravá-lo em `localStorage`, `sessionStorage`, cookie legível por script nem em URL, SHALL recuperar a sessão ao carregar a página por `POST /api/v1/auth/refresh`, e SHALL renovar o token uma única vez, com uma só chamada em andamento, ao receber 401 em uma requisição autenticada.

#### Scenario: Recarregar a página
- **GIVEN** um usuário com sessão ativa
- **WHEN** ele recarrega a página
- **THEN** a aplicação recupera a sessão pelo refresh, sem pedir o login de novo

#### Scenario: Sem sessão ao carregar
- **WHEN** o refresh responde 401 ao carregar a página
- **THEN** o usuário é levado ao login

#### Scenario: Token expirado durante o uso
- **GIVEN** um access token expirado
- **WHEN** uma requisição autenticada recebe 401
- **THEN** o cliente renova o token e repete a requisição uma vez

#### Scenario: Várias requisições ao expirar
- **GIVEN** várias requisições simultâneas que recebem 401
- **WHEN** o token é renovado
- **THEN** só uma chamada de refresh é feita e todas as requisições são repetidas com o novo token

#### Scenario: Renovação recusada
- **WHEN** o refresh responde 401 ou 403
- **THEN** a sessão é encerrada e o usuário volta ao login

#### Scenario: Renovação indisponível
- **WHEN** o refresh falha por rede fora do ar ou erro 5xx
- **THEN** a sessão em memória é mantida e a requisição original falha com o erro que recebeu

#### Scenario: Logout durante a renovação
- **GIVEN** uma renovação em andamento
- **WHEN** o usuário sai e a resposta da renovação chega depois
- **THEN** a resposta é ignorada e a sessão continua encerrada

#### Scenario: Nada em armazenamento do navegador
- **WHEN** o usuário conclui o login
- **THEN** nenhum token nem dado do 2FA está em `localStorage` ou `sessionStorage`

### Requirement: Logout
O sistema SHALL encerrar a sessão por `POST /api/v1/auth/logout`, SHALL descartar o token e todo dado do servidor guardado em memória (cache de consultas) e SHALL voltar ao login, mesmo que a chamada ao backend falhe. O mesmo descarte SHALL ocorrer quando a sessão terminar por renovação recusada.

#### Scenario: Sair
- **GIVEN** um usuário autenticado
- **WHEN** ele escolhe sair
- **THEN** o logout é chamado, a sessão e o cache de dados somem da memória e a tela de login aparece

#### Scenario: Falha de rede no logout
- **WHEN** a chamada de logout falha
- **THEN** a sessão local e o cache de dados são descartados mesmo assim

#### Scenario: Sessão encerrada pela renovação
- **GIVEN** um usuário autenticado com dados em cache
- **WHEN** a renovação da sessão é recusada pelo backend (401 ou 403)
- **THEN** a sessão e o cache de dados são descartados e o usuário volta ao login

### Requirement: Rotas protegidas por papel
O sistema SHALL liberar as rotas autenticadas só com sessão ativa, SHALL ler o papel da claim `role` do access token apenas para decidir o que exibir, SHALL levar o usuário sem sessão ao login e depois de volta à rota pedida, SHALL mostrar "acesso negado" a quem não tem o papel da rota, e SHALL tratar a autorização do backend como a única regra de segurança.

#### Scenario: Sem sessão
- **WHEN** um usuário sem sessão abre uma rota autenticada
- **THEN** ele vai ao login e, após entrar, volta à rota pedida

#### Scenario: Papel insuficiente
- **GIVEN** um profissional autenticado
- **WHEN** ele abre uma rota exclusiva do admin
- **THEN** a tela mostra "acesso negado" e nada da área do admin é carregado

#### Scenario: Backend nega
- **WHEN** uma rota falha porque o backend respondeu 403 (erro lançado pelo carregamento ou ação da rota)
- **THEN** a interface mostra "acesso negado" e não tenta de novo

### Requirement: Nada sensível no navegador ou no console
O sistema SHALL NOT registrar no console, em armazenamento ou em relatório de erro senha, código de 2FA, segredo TOTP, URI do QR, código de recuperação ou token, SHALL limpar esses valores do estado ao sair da etapa em que são usados, e SHALL marcar os campos de senha e de código para o navegador não os guardar no histórico de formulário.

#### Scenario: Console limpo de segredos
- **WHEN** o fluxo completo de login, cadastro do 2FA e logout é executado nos testes
- **THEN** nenhuma chamada ao console contém senha, código, segredo, URI nem token

#### Scenario: Estado limpo
- **WHEN** o usuário sai da etapa de cadastro do 2FA
- **THEN** o segredo, a URI e os códigos de recuperação não permanecem no estado da aplicação
