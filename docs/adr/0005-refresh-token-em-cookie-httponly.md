# ADR 0005: Login em etapas, 2FA para todos e refresh token em cookie

- **Status:** Aceita. Change `identity-jwt-2fa`. A decisão de exigir 2FA do admin é do Daniel, registrada no design.
- **Evidência:** `openspec/changes/archive/2026-12-13-identity-jwt-2fa/design.md` (decisões 3 a 8); `backend/app/modules/identity/`; `backend/app/shared/security.py`.

## Contexto

O `AGENTS.md` pede e-mail e senha, JWT, roles e 2FA obrigatório para profissionais. O sistema guarda dado de saúde, e o admin é a conta mais poderosa.

## Decisão

- Senha com argon2id (mínimo de 12 caracteres). Login de e-mail inexistente executa uma verificação contra hash falso para não revelar contas por tempo.
- Login em etapas: a senha correta devolve um JWT temporário (`typ=challenge`, 5 minutos) e o próximo passo (`password_change_required`, `mfa_enrollment_required` ou `mfa_required`). Nenhum token de sessão sai antes de todas as exigências.
- **2FA TOTP obrigatório para todos**, inclusive admin, com 8 códigos de recuperação de uso único (hash). Segredo TOTP cifrado com Fernet.
- Access token JWT HS256 de 15 minutos, validado também contra o estado da conta (um SELECT por requisição).
- Refresh token opaco (256 bits), guardado em hash, **com rotação e detecção de reuso** (reuso revoga a família), entregue em cookie `HttpOnly`, `SameSite=Strict`, `Path=/api/v1/auth`, `Secure` em produção.
- Bloqueio por conta no banco: 5 falhas, 15 minutos, com resposta igual à de credencial inválida.

## Consequências

- O refresh token não é acessível a scripts do navegador.
- O bloqueio por conta permite bloquear a conta de outra pessoa de propósito; mitigação futura: limite por IP e CAPTCHA (não implementados).
- Sem e-mail no sistema, não há autoatendimento para perda do autenticador: profissional recupera pelo admin; admin, pela CLI (`python -m app.cli reset-2fa`), que exige acesso ao servidor.
- Vazamento do `JWT_SECRET` ou da `ENCRYPTION_KEY` é o risco principal; a subida em produção é recusada com segredo fraco. Trocar a `ENCRYPTION_KEY` exige recriptografar os segredos TOTP.
