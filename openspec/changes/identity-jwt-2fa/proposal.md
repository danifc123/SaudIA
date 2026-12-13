# Proposal

## Why

Nenhuma funcionalidade do SaudIA pode existir sem saber quem está usando o sistema. O AGENTS.md exige autenticação por e-mail e senha, JWT, papéis (admin e profissional) e 2FA obrigatório para profissionais (nesta mudança, ampliado também ao admin), e todas as próximas fases dependem disso: o isolamento por RLS (Fase 2) usa a identidade do profissional logado, e templates, integrações e laudos só fazem sentido com um dono autenticado. Fazer a identidade agora, antes de qualquer dado clínico, evita retrofit de segurança e deixa o acesso protegido desde o primeiro endpoint de negócio.

## What Changes

- Novo módulo `identity` no backend (`backend/app/modules/identity/` com `models/`, `schemas/`, `routers/`, `services/`, `repositories/`).
- Login por e-mail e senha, com senha guardada com hash forte e mensagens de erro que não revelam se o e-mail existe.
- Sessão por JWT: access token curto e refresh token opaco com rotação, guardado em hash no PostgreSQL, revogável e entregue em cookie HttpOnly.
- 2FA por TOTP (app autenticador), **obrigatório para todos os usuários, admin e profissionais**: cadastro com QR code, verificação no login e códigos de recuperação de uso único.
- Papéis `admin` e `profissional`, com dependências de autorização reutilizáveis pelos outros módulos.
- Gestão de contas pelo admin pela API: criar profissional, suspender, reativar e redefinir senha e 2FA. O primeiro admin nasce por um comando de CLI (`create-admin`), que também oferece `reset-2fa` para recuperar o acesso de um admin que perdeu o autenticador.
- Proteção contra força bruta: bloqueio temporário da conta após falhas consecutivas.
- Primeira migração de negócio (usuários, refresh tokens e códigos de recuperação) e novas variáveis de ambiente (`JWT_SECRET`, `ENCRYPTION_KEY` etc.), com `.env.example` atualizado.
- Pontos compartilhados em `backend/app/shared/` (hash de senha, JWT, criptografia do segredo TOTP), criados só porque esta mudança precisa deles.

### Fora de escopo

- Telas de login, 2FA e gestão de contas no frontend (mudança própria, depois, usando UI/UX).
- Recuperação de senha por e-mail, verificação de e-mail e qualquer envio de e-mail (a redefinição é feita pelo admin).
- Login social (Google etc.) e SSO.
- Módulo `organizations` (clínicas, planos) e `compliance` (trilha de auditoria, consentimento): aqui só há log de eventos de segurança sem conteúdo.
- RLS e dados de paciente (Fase 2), limite de requisições por IP e proteção contra bots.
- Chave de IA própria do profissional (Fase de `shared/ai`).

## Capabilities

### New Capabilities

- `user-authentication`: login por e-mail e senha, emissão e renovação de tokens, logout, revogação de sessão e proteção contra força bruta.
- `two-factor-authentication`: cadastro, verificação e recuperação de TOTP, obrigatório para todos os usuários.
- `account-management`: ciclo de vida das contas feito pelo admin (criar, suspender, reativar, redefinir), criação do primeiro admin e recuperação do 2FA do admin por CLI.
- `role-based-access`: papéis `admin` e `profissional` e a regra de que o admin não acessa dados clínicos.

### Modified Capabilities

Nenhuma. As novas variáveis de ambiente seguem o requisito existente de configuração por ambiente de `backend-api-foundation`, sem mudar seu comportamento.

## Impact

- **Módulos afetados:** `identity` (novo). `shared/` ganha segurança e criptografia. Nenhum outro módulo existe ainda; `organizations` e `compliance` ficam para depois.
- **Impacto LGPD/privacidade:** passam a existir dados pessoais de profissionais (nome e e-mail). Senhas só em hash, segredo TOTP criptografado em repouso, refresh tokens só em hash, e nenhum desses valores (nem senha, token ou código) pode aparecer em log. Não há dado clínico nem de paciente nesta mudança, então RLS não se aplica ainda; as tabelas de identidade não são dados de paciente.
- **Código novo:** `backend/app/modules/identity/`, `backend/app/shared/`, comando `app.cli`, migração `0002`, testes unitários e de integração.
- **Dependências novas:** hash de senha (argon2), JWT, TOTP e criptografia simétrica (bibliotecas a confirmar na implementação).
- **APIs:** rotas REST em `/api/v1/auth/` e `/api/v1/users/`. Mudança de contrato: `.env.example` passa a exigir `JWT_SECRET` e `ENCRYPTION_KEY`.
