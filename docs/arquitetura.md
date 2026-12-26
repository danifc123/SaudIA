# Arquitetura

Este documento descreve **como o backend do SaudIA está organizado hoje** e quais regras de dependência o código segue. Ele nasce do código em `backend/app/` (estado de 2026-12-14); o que ainda não existe aparece na seção [Alvo ainda não implementado](#alvo-ainda-nao-implementado).

> **Graus de certeza usados nesta documentação**
> - **Verificado**: li o código, a migration ou a spec citada.
> - **Inferido**: dedução do que li; confirme antes de depender.
> - **Não verificado**: não rodei nem observei.

## Visão geral

O SaudIA é um **monólito modular**: um único backend FastAPI dividido em módulos, mais um processo `worker` que usa a mesma imagem e o mesmo código. Não há microserviços. (Verificado: [`backend/app/main.py`](../backend/app/main.py), [`docker-compose.yml`](../docker-compose.yml).)

| Peça | O que é | Onde |
|---|---|---|
| API | FastAPI, rotas REST em `/api/v1/...` e `GET /health` | `backend/app/main.py` |
| Worker | Processo que consome a fila de tarefas (`python -m app.worker`) | `backend/app/worker.py` |
| Banco | PostgreSQL 17 (imagem `postgres:17`), acessado com SQLAlchemy 2 e Alembic | `docker-compose.yml`, `backend/app/database.py` |
| CLI | Criação do primeiro admin e recuperação do 2FA de admin (`python -m app.cli`) | `backend/app/cli.py` |
| Frontend | Vite + React 19 + TypeScript. Hoje só a página inicial | `frontend/src/App.tsx` |

## Estrutura de pastas (real)

Verificado com `git ls-files`.

```text
SaudIA/
├── AGENTS.md  CLAUDE.md  README.md  CONTRIBUTING.md
├── Makefile  docker-compose.yml  .env.example
├── .github/workflows/ci.yml
├── docs/                         (esta documentação, ADRs e assets visuais)
├── openspec/                     (specs vigentes e changes arquivadas)
├── backend/
│   ├── app/
│   │   ├── main.py  config.py  database.py  dependencies.py
│   │   ├── access_log.py  cli.py  worker.py
│   │   ├── modules/
│   │   │   ├── identity/      (models, schemas, routers, services, repositories)
│   │   │   ├── integrations/  (idem)
│   │   │   ├── patients/      (idem)
│   │   │   └── templates/     (idem)
│   │   └── shared/
│   │       ├── ai/            (interface do provedor e adaptadores)
│   │       ├── jobs/          (fila em tabela, runner, registro de executores)
│   │       └── crypto.py  rls.py  security.py  security_log.py
│   ├── migrations/versions/   (0001 a 0006)
│   ├── tests/                 (unit/, integration/, support/)
│   └── Dockerfile  pyproject.toml  alembic.ini
└── frontend/
    └── src/                   (App.tsx, main.tsx, testes)
```

Diferenças em relação ao alvo descrito no `AGENTS.md`: ver [Alvo ainda não implementado](#alvo-ainda-nao-implementado).

## Camadas de um módulo

Cada módulo em `backend/app/modules/<modulo>/` tem as mesmas pastas (verificado):

| Pasta | Responsabilidade |
|---|---|
| `routers/` | Rotas HTTP. Traduzem erros de negócio em status HTTP. Montam o service da requisição por dependência do FastAPI. |
| `schemas/` | Contratos de entrada e saída (Pydantic). Entradas usam `extra="forbid"` onde o cadastro é mínimo. |
| `services/` | Regras de negócio. **Não fazem query direta.** |
| `repositories/` | Único lugar com acesso a dados (SQLAlchemy). |
| `models/` | Tabelas (SQLAlchemy declarativo, base em `app/database.py`). |

### Regra de dependência

Regras do `AGENTS.md` (seção 3) e como o código as aplica:

1. **Service nunca consulta o banco diretamente**; usa o repository do próprio módulo. (Inferido do padrão dos módulos lidos; não há verificação automática.)
2. **Um módulo não acessa tabela nem repository de outro.** Exemplo verificado: o router do Drive usa `PatientService` (interface pública de `patients`) para associar arquivos a pacientes, e `AICredentialService` (de `identity`) é usado pelo módulo `templates` por dependência do FastAPI.
3. **Nenhum módulo chama provedor de IA direto.** O contrato único é `shared/ai/base.py` (`AIProvider.generate`). Os adaptadores ficam em `shared/ai/providers/` e são escolhidos por nome em `shared/ai/registry.py`.
4. **Tarefa pesada roda no worker**, nunca na requisição. Hoje: importação do PDF do modelo (`template.import`) e sincronização do Drive.

`identity` é a base de autenticação e autorização: expõe `get_current_user` e `require_roles(...)` (`modules/identity/services/authorization.py`), usados pelos demais módulos. Rotas clínicas usam `require_roles(Role.PROFISSIONAL)`, o que **exclui o admin**.

## Sessão de banco e isolamento (RLS)

Verificado em `backend/app/shared/rls.py`, `backend/app/database.py` e nas migrations `0003` a `0006`.

- Toda transação da aplicação executa `SET LOCAL ROLE saudia_app`. Esse papel é `NOLOGIN`, sem superusuário e sem `BYPASSRLS`.
- Rotas clínicas chamam `bind_current_user(session, user.id)`, que grava `app.current_user_id` na transação (`set_config(..., true)`).
- As tabelas `patients`, `ai_credentials`, `jobs`, `templates`, `drive_connections` e `drive_files` têm `ENABLE` e `FORCE ROW LEVEL SECURITY` e uma política `<tabela>_owner_isolation` com `owner_id = nullif(current_setting('app.current_user_id', true), '')::uuid`.
- Sem contexto definido, a política não casa com nenhuma linha (falha fechada).
- Além da RLS, os repositories filtram por `owner_id` na aplicação (segunda camada). Inferido do design da change `patients-rls`; confirme no repository de cada módulo ao alterá-lo.

Decisão completa: [ADR 0003](adr/0003-rls-com-papel-saudia-app.md).

## Fila de tarefas

Verificado em `backend/app/shared/jobs/` e `backend/app/worker.py`.

- Tabela `jobs` (colunas em [modelo-de-dados.md](modelo-de-dados.md)). Estados: `pending`, `running`, `succeeded`, `failed`.
- O worker reserva a próxima tarefa pela função SQL `claim_next_job(...)`, `SECURITY DEFINER`, que usa `FOR UPDATE SKIP LOCKED` e devolve só `id`, `owner_id` e `type` (nunca o payload).
- Depois da reserva, a execução roda numa sessão ligada ao dono (`bind_current_user`), então o executor só enxerga os dados dele.
- Erro repetível com tentativas sobrando volta a `pending` com espera `JOB_BACKOFF_SECONDS * 2^(tentativa-1)`. Esgotadas as tentativas, ou erro permanente, a tarefa termina em `failed` com um `error_code`.
- Executores registrados no worker: `template.import` e a sincronização do Drive (esta só se as três variáveis `GOOGLE_*` estiverem definidas, ver [configuracao.md](configuracao.md)). Os embutidos vêm de `shared/jobs/handlers.py`.
- O profissional consulta o estado da tarefa em `GET /api/v1/jobs/{job_id}` (sem o payload).

Decisão: [ADR 0002](adr/0002-fila-de-tarefas-em-tabela-postgresql.md).

## Camada de IA

Verificado em `backend/app/shared/ai/`.

- Interface única: `AIProvider.generate(AIRequest) -> AIResponse`. O pedido aceita mensagens de texto, anexos (bytes + MIME), formato `text` ou `json`, `max_tokens` e `timeout`.
- Provedores registrados: `anthropic`, `gemini`, `openai`, `openai_compatible` (exige `base_url`) e `fake` (só fora de produção).
- A credencial é **por profissional** (`ai_credentials`, uma por dono). A chave é cifrada com Fernet e a resposta da API devolve só o final mascarado.

Decisão: [ADR 0004](adr/0004-abstracao-shared-ai.md).

## Autenticação e sessão

Verificado em `modules/identity/` e `shared/security.py`.

- Senha: argon2id; mínimo de 12 caracteres.
- Login em etapas: senha correta devolve um `challenge_token` (JWT de tipo `challenge`, 5 min por padrão) e o próximo passo exigido (`password_change_required`, `mfa_enrollment_required` ou `mfa_required`). Só depois do 2FA saem os tokens de sessão.
- Access token: JWT HS256, 15 min por padrão. Refresh token: opaco, guardado só em hash, 7 dias por padrão, em cookie `HttpOnly`, `SameSite=Strict`, restrito a `/api/v1/auth` (`Secure` em produção).
- Reuso de um refresh token já revogado revoga a família inteira.
- Bloqueio por tentativas: 5 falhas, bloqueio de 15 min (valores padrão em `config.py`).

Decisão: [ADR 0005](adr/0005-refresh-token-em-cookie-httponly.md).

<a id="alvo-ainda-nao-implementado"></a>

## Alvo ainda não implementado

O `AGENTS.md` e o `openspec/config.yaml` descrevem como alvo itens que **não existem no código** (verificado: não há pasta em `backend/app/modules/` e nenhum router no `main.py`):

| Item | Fonte do alvo | Situação no código |
|---|---|---|
| Módulo `compliance` (auditoria, consentimento, exportação e exclusão LGPD) | `AGENTS.md` seção 3 | Não existe. `security_log.py` registra eventos técnicos e cita o `compliance` como futura trilha formal. |
| Módulo `organizations` (clínicas, planos e contas) | `AGENTS.md` seção 3 | Não existe. A gestão de contas está em `identity` (`/api/v1/users`). |
| Módulo `reports` (geração, editor, revisão, exportação PDF e Word) | `AGENTS.md` seção 3 | Não existe. |
| Pseudonimização antes da IA | `AGENTS.md` seção 4 | Não existe (busca por "pseudonim" em `backend/app` sem resultado). Ver [seguranca-e-privacidade.md](seguranca-e-privacidade.md). |
| Testes E2E (`backend/tests/e2e/`) | `AGENTS.md` seção 3 e 7 | Não existe a pasta. |
| Consumo da `libPersonal` no frontend | `AGENTS.md` seção 6 | `frontend/package.json` não a lista. |
| Serviço `frontend` no Docker Compose | — | O Compose tem só `db`, `backend` e `worker`. |
