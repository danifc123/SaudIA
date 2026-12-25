# Spec Delta

## MODIFIED Requirements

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
