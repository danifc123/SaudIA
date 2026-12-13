# Design

## Context

A Fase 0 entregou o backend base (FastAPI, SQLAlchemy síncrono com psycopg 3, Alembic com a revisão `0001`, `GET /health`, log de acesso sem query string) e as specs principais em `openspec/specs/`. Motivação e escopo estão em `proposal.md`; os requisitos, nas specs desta mudança.

Restrições do AGENTS.md que moldam o desenho: monólito modular com `models/ schemas/ routers/ services/ repositories/` por módulo; services nunca fazem query direta (repositories isolam o acesso); módulos só conversam por services; `shared/` guarda segurança e criptografia; 2FA obrigatório para profissionais; nada de conteúdo sensível em log; dados de teste somente fictícios.

## Goals / Non-Goals

**Goals:**
- Identidade completa no backend: login, 2FA TOTP, sessão com refresh rotativo, papéis e gestão de contas pelo admin.
- Dependências de autorização prontas e testadas para os próximos módulos usarem (`patients` na Fase 2).
- Segredos protegidos em repouso e fora de log, com falha cedo na configuração.

**Non-Goals:**
- Telas, e-mail, SSO, limite por IP, auditoria completa (`compliance`) e RLS.
- Generalizar para múltiplos tenants/clínicas: a conta pertence ao sistema; `organizations` virá depois.

## Decisions

1. **Usuários e gestão de contas ficam no módulo `identity`.**
   O AGENTS.md atribui login, JWT, 2FA e roles ao `identity`, e a gestão de "contas" ao `organizations` junto com clínicas e planos. Como `organizations` ainda não existe e o admin só precisa de CRUD básico de usuário, a tabela `users` e os endpoints de gestão ficam em `identity`. Quando `organizations` chegar, ele consome `identity` por service (ex.: associar usuário a clínica) sem acessar a tabela. Alternativa: criar `organizations` agora, o que seria estrutura "por precaução".

2. **Hash de senha com argon2id (`argon2-cffi`).**
   Algoritmo recomendado para senhas, com parâmetros padrão da biblioteca e rehash transparente se os parâmetros mudarem. Alternativa: bcrypt (limite de 72 bytes, menos resistente a GPU). Para evitar enumeração por tempo, o login de e-mail inexistente executa uma verificação contra um hash falso.

3. **Access token JWT HS256 (PyJWT), 15 minutos, validado também contra o estado da conta.**
   Segredo em `JWT_SECRET`. Claims: `sub`, `role`, `typ=access`, `exp`, `iat`, `jti`. A dependência de autenticação, além de verificar assinatura e expiração, carrega o usuário e recusa conta suspensa (um SELECT por requisição, aceitável nesse volume e necessário para o cenário de suspensão). Alternativa: RS256, sem ganho num monólito com um único emissor/validador.

4. **Refresh token opaco, em hash, com rotação e detecção de reuso.**
   256 bits aleatórios, guardado como SHA-256 na tabela `refresh_tokens` com `family_id`, `expires_at`, `revoked_at` e `replaced_by`. Cada uso gera um novo token e revoga o anterior; apresentar um token já trocado revoga a família inteira. Entregue em cookie `HttpOnly; SameSite=Strict; Path=/api/v1/auth`, `Secure` em produção. Alternativa: JWT como refresh, que não permite revogar nem detectar reuso sem estado.

5. **Fluxo de login em etapas com tokens temporários de escopo único.**
   `POST /api/v1/auth/login` devolve um de: `password_change_required`, `mfa_enrollment_required` ou `mfa_required`, conforme o estado do usuário (admin e profissional seguem o mesmo fluxo). A resposta traz um JWT temporário (`typ=challenge`, 5 minutos, escopo específico) que só vale para o endpoint seguinte. Ordem: troca de senha, cadastro do 2FA, verificação, emissão dos tokens. Assim nenhum access/refresh token sai antes de todas as exigências. O 2FA é obrigatório para todos os usuários (decisão do Daniel: o admin é a conta mais poderosa, então não fica de fora).

6. **TOTP com `pyotp`, segredo criptografado com Fernet.**
   SHA-1, 6 dígitos, 30 s (compatível com os apps comuns), tolerância de ±1 passo, e o último passo aceito é gravado para recusar reuso. O segredo fica criptografado em repouso com `ENCRYPTION_KEY` (Fernet, em `shared/crypto.py`). Alternativa: guardar o segredo em texto aberto, rejeitada por ser dado de autenticação sensível.

7. **Códigos de recuperação em hash.**
   8 códigos aleatórios de alta entropia, exibidos uma única vez e guardados como SHA-256 (alta entropia dispensa KDF lento), marcados como usados ao consumo.

8. **Bloqueio por conta no banco.**
   Colunas `failed_attempts` e `locked_until` em `users`: 5 falhas consecutivas (senha ou TOTP) bloqueiam por 15 minutos; sucesso zera. A resposta de bloqueio é idêntica à de credencial inválida. Funciona com vários processos porque o estado está no PostgreSQL. Trade-off: permite bloquear a conta de outra pessoa de propósito (ver Riscos). Limite por IP fica para depois.

9. **Autorização por dependências reutilizáveis, públicas para os outros módulos.**
   `get_current_user` (qualquer usuário autenticado) e `require_roles(...)` ficam em `identity/services/` e são a interface pública do módulo. Rotas de negócio exigem autenticação por padrão; apenas `/health` e o fluxo de login são abertos. Rotas clínicas futuras usarão `require_roles(Role.PROFISSIONAL)`, o que já exclui o admin, e a posse do registro será checada na Fase 2.

10. **Pontos em `shared/`.**
    `shared/security.py` (hash de senha, emissão e validação de JWT, geração e hash de tokens) e `shared/crypto.py` (Fernet). Criados agora porque esta mudança os usa; nada além disso.

11. **Configuração nova e falha cedo.**
    `JWT_SECRET`, `ENCRYPTION_KEY`, `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS`, `ENVIRONMENT` (a flag `Secure` do cookie é derivada de `ENVIRONMENT=production`, sem variável própria; também configuráveis: `CHALLENGE_TOKEN_MINUTES`, `MAX_FAILED_ATTEMPTS`, `LOCKOUT_MINUTES`). Em `production`, a aplicação recusa subir com segredo curto ou valor de exemplo, citando só o nome da variável. `.env.example` traz valores de exemplo claramente não secretos.

12. **Dados e migração.**
    Migração `0002` cria `users` (e-mail com índice único em minúsculas, papel com restrição, status, flags de troca de senha e 2FA, contadores), `refresh_tokens` e `recovery_codes`. Sem RLS: não são dados de paciente.

13. **CLI e logs.**
    `python -m app.cli create-admin` pede a senha por `getpass`, nunca por argumento, e `python -m app.cli reset-2fa --email` invalida o 2FA de um admin que perdeu o autenticador (é o único caminho, já que não existe admin acima dele; exige acesso ao servidor). Eventos de segurança (login ok/falha, bloqueio, 2FA, suspensão) vão para o logger `saudia.security` com identificador do usuário e resultado, sem e-mail, senha, tokens ou códigos; a trilha de auditoria formal fica para `compliance`.

14. **Estratégia de testes.**
    Unitários com dependências mockadas (hash, JWT, TOTP com relógio injetado, services com repositórios falsos); integração com PostgreSQL real para repositórios, migração e os fluxos HTTP completos; testes de log (`caplog`) provando ausência de segredos; e-mails de teste no domínio reservado `exemplo.test`. Antes de implementar cada biblioteca, confirmar a API atual na documentação.

## Risks / Trade-offs

- **Bloqueio de conta como vetor de negação de serviço** → bloqueio curto (15 min) e sem revelar o motivo; limite por IP e CAPTCHA em mudança futura; admin pode ver o status.
- **Um SELECT por requisição para validar a conta** → aceitável no volume do piloto; reavaliar com cache curto se virar gargalo.
- **Perda do aplicativo autenticador** → códigos de recuperação e redefinição pelo admin (para profissionais) ou pela CLI (para admins); sem e-mail, não há autoatendimento.
- **Admin único trancado fora** → o comando `reset-2fa` exige acesso ao servidor e revoga as sessões; documentar o procedimento antes de dados reais.
- **Vazamento de `JWT_SECRET` ou `ENCRYPTION_KEY`** → só por ambiente, falha em produção com valor fraco, rotação como procedimento a documentar antes de dados reais; trocar `ENCRYPTION_KEY` exige recriptografar os segredos TOTP.
- **Cookie `Secure` só em produção** → em desenvolvimento HTTP o cookie viaja sem TLS; aceitável localmente, e a configuração de produção é verificada na subida.
- **Ordem do fluxo com vários desafios é fácil de errar** → testes cobrem cada transição e a ausência de tokens antes do fim.

## Migration Plan

Sem sistema anterior em uso. Implantação = aplicar a migração `0002` (`make migrate`) e definir as variáveis novas no `.env`. Rollback = reverter a migração (`downgrade`) e o código; nenhum dado de negócio existe ainda.

## Open Questions

- Valores finais de bloqueio (5 falhas, 15 minutos) e de expiração (15 minutos, 7 dias de refresh): configuráveis, ajustáveis sem mudar as specs.
- Política de senha além do mínimo de 12 caracteres (lista de senhas comuns): avaliar na implementação.

## Desvios registrados na implementação

- `REFRESH_COOKIE_SECURE` não existe: o flag `Secure` vem de `ENVIRONMENT == production`.
- O token temporário (challenge) é sem estado e vale 5 minutos; o limite de tentativas contém o abuso.
- O relógio é injetável (`get_clock`) e `decode_token` confere a expiração pelo relógio recebido.
- A troca da própria senha preserva a sessão cujo refresh token vem no cookie e revoga as demais.
- A API recusa (403) redefinir o 2FA de um admin; isso só é possível pela CLI.
- A CLI mostra traceback se o banco estiver inacessível (melhoria futura).
- A varredura de rotas protegidas nos testes depende de `_IncludedRouter` do FastAPI 0.168.
