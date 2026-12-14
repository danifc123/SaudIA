# ADR 0002: Fila de tarefas em tabela do PostgreSQL

- **Status:** Aceita. Definida em `AGENTS.md` (seção 2); desenho na change `ai-foundation`.
- **Evidência:** `openspec/changes/archive/2026-12-13-ai-foundation/design.md` (decisões 6 a 9); `backend/app/shared/jobs/`; `backend/app/worker.py`; `docker-compose.yml`; migration `0004`.

## Contexto

Importar PDF, ler o Drive e (no futuro) gerar laudos são tarefas pesadas que não devem rodar dentro da requisição. O `AGENTS.md` pede uma fila em tabela do PostgreSQL com worker e só migrar para Redis se o volume crescer.

## Decisão

Tabela `jobs` com `status` (`pending`, `running`, `succeeded`, `failed`), tentativas, `run_after` e `locked_until`. O worker (`python -m app.worker`, serviço próprio no Compose) reserva tarefas pela função SQL `claim_next_job`, com `FOR UPDATE SKIP LOCKED`, e consulta a fila por polling (`JOB_POLL_SECONDS`). Falha repetível volta à fila com espera exponencial; esgotadas as tentativas, a tarefa falha com um `error_code`. Os executores são registrados por tipo. Alternativas rejeitadas no design: Redis/Celery (fora do `AGENTS.md`) e `LISTEN/NOTIFY` (desnecessário).

## Consequências

- Sem nova infraestrutura além do PostgreSQL.
- Polling consome o banco; o design aceita isso no volume do piloto e manda revisar se crescer.
- A função `claim_next_job` é `SECURITY DEFINER` (superfície sensível): devolve só `id`, `owner_id` e `type`, com `search_path` fixo, e só o papel da aplicação pode executá-la. Detalhes em [ADR 0003](0003-rls-com-papel-saudia-app.md).
- O `payload` e o `result` não podem carregar conteúdo clínico em texto claro: quem enfileira passa identificadores.
