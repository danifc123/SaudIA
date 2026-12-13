# Design

## Context

Veja `proposal.md` (Why). Estado atual: `shared/crypto.py` já oferece Fernet; `shared/rls.py` + `bind_current_user` já aplicam RLS por dono (Fase 2) e o padrão da migração 0003 (papel `saudia_app`, `ENABLE`+`FORCE`, política `nullif(current_setting('app.current_user_id', true),'')::uuid`) deve ser repetido. O `httpx` hoje é só dependência de desenvolvimento. O backend é síncrono (SQLAlchemy 2.0 sync + psycopg 3), então o worker também será síncrono.

## Goals / Non-Goals

**Goals:**
- Uma interface pequena, estável e fácil de falsear, que cubra os 4 tipos de provedor.
- Chave de API cifrada, mascarada e fora de log, com o mesmo isolamento por RLS de pacientes.
- Fila simples e correta (sem duplicidade, com tentativa e recuperação), sem Redis.

**Non-Goals:**
- Streaming, chamadas de ferramenta (tool use), embeddings e fallback automático entre provedores.
- Pseudonimização (fica na fase que envia dado clínico).
- Agendamento recorrente e prioridades de fila.

## Decisions

**1. Interface `AIProvider` com um método `generate`.** Entrada: `AIRequest` (instruções de sistema, lista de mensagens de texto, anexos opcionais `bytes` + tipo MIME, `response_format` texto ou JSON, `max_tokens`, `timeout`). Saída: `AIResponse` (`text`, `usage` com contagem de tokens, `model`). Fica em `shared/ai/base.py`, com erros em `shared/ai/errors.py` (`AIAuthenticationError`, `AIRateLimitError`, `AIUnavailableError`, `AIInvalidResponseError`, `AITimeoutError`, `AIUnsupportedProviderError`), cada um com `retryable`. *Alternativa:* expor métodos por tarefa (`extract_template`, `fill_report`): rejeitada, porque acopla a base ao domínio; os módulos montam o prompt e a base só transporta.

**2. `httpx` direto, sem SDK de cada provedor.** Um adaptador por provedor em `shared/ai/providers/` (`anthropic.py`, `openai.py`, `gemini.py`, `openai_compatible.py`) fala com a API REST. `openai_compatible` é a base de `openai` (muda só o endereço base padrão). Vantagens: uma dependência (`httpx` passa a ser dependência de runtime), testes por `httpx.MockTransport` sem rede e sem chave, superfície pequena. *Alternativa:* SDKs oficiais: rejeitada (3 dependências pesadas, versões e tipos divergentes, difícil de simular de forma uniforme). Antes de implementar cada adaptador, conferir a documentação atual de cada API (formato de PDF/imagem, cabeçalhos e versão) via Context7; o contrato de teste só valida o que o adaptador envia e traduz.

**3. Registro por nome.** `shared/ai/registry.py` mapeia `"anthropic" | "openai" | "gemini" | "openai_compatible" | "fake"` a uma fábrica `(modelo, chave, base_url) -> AIProvider`; nome desconhecido levanta `AIUnsupportedProviderError`. O provedor `fake` é registrado só quando habilitado (teste/desenvolvimento) e é recusado em produção na validação de configuração.

**4. Credencial dentro do módulo `identity`.** A credencial é dado da conta do profissional e `identity` já guarda segredos (TOTP cifrado). Tabela `ai_credentials` (`id`, `owner_id` único FK `users`, `provider`, `model`, `base_url` nulo, `encrypted_api_key`, `key_suffix`, timestamps) com `models/ repositories/ services/ schemas/ routers/` do `identity`. Chave cifrada com `shared/crypto` e a chave Fernet da configuração; `key_suffix` guarda os 4 últimos caracteres para mascarar (`••••abcd`) sem decifrar. Uma credencial por profissional (índice único em `owner_id`); trocar substitui. Rotas (profissional, admin 403): `PUT /api/v1/ai-credential`, `GET`, `DELETE`, `POST /api/v1/ai-credential/test`. *Alternativa:* módulo novo `ai`: rejeitada, porque AGENTS.md lista os módulos e a credencial pertence à identidade do usuário; evita camada "por precaução".

**5. Service público `AICredentialService(...).provider()` (service já ligado ao dono).** Outros módulos o obtêm por dependência do FastAPI e nunca tocam tabela, repository nem chave. Ele decifra na hora, monta o provedor pelo registro e devolve só o `AIProvider`; a chave não sai do service. Ausência de credencial levanta `AICredentialNotFoundError`. `base_url` aceita só `http(s)` e é validada no schema; em produção exige `https`, exceto para `localhost`/rede interna configurada, para o caso de Ollama local (decisão simples: aceitar `http` apenas para hosts de loopback ou privados).

**6. Fila em `shared/jobs` com `SELECT … FOR UPDATE SKIP LOCKED`.** Tabela `jobs` (`id`, `owner_id` FK `users`, `type`, `payload` JSONB, `status` `pending|running|succeeded|failed`, `attempts`, `max_attempts`, `run_after`, `locked_until`, `result` JSONB, `error_code`, timestamps). O worker reserva uma tarefa em uma transação (`pending` com `run_after <= now`, ou `running` com `locked_until` vencido), marca `running` e `locked_until`, e commita. Falha repetível: `attempts+1`, `run_after = now + base·2^n`; esgotado ou não repetível: `failed` com `error_code`. *Alternativas:* Redis/Celery: rejeitados por AGENTS.md ("migrar só se crescer"); `LISTEN/NOTIFY`: desnecessário, o worker faz polling curto.

**7. RLS e worker.** `jobs` tem RLS pela mesma política por dono. O worker precisa localizar tarefas de todos os donos sem ser superusuário: usa uma **função `SECURITY DEFINER`** `claim_next_job()` (criada na migração, dona do papel de migração, com `search_path` fixo) que faz a reserva e devolve só `id`, `owner_id` e `type`. Em seguida o worker abre a transação de execução com `bind_current_user(owner_id)` e lê/atualiza a tarefa sob RLS normal; assim o executor só enxerga dados do dono. *Alternativa:* papel do worker com `BYPASSRLS`: rejeitada, porque o executor poderia ler dados de outros profissionais por engano.

**8. Executores registrados por tipo.** `shared/jobs/registry.py`: `register(type, handler)`; o handler recebe `(session, job)` já no contexto do dono e levanta `RetryableJobError`/`PermanentJobError`. Esta fase entrega só o mecanismo e um tipo de teste (`noop`), os tipos reais virão com `templates` e `reports`. O `payload` e o `result` nunca vão a log; nesta fase o payload não pode carregar dado clínico em texto claro (regra para quem enfileirar: passar identificadores, não conteúdo).

**9. Worker como processo próprio.** `python -m app.worker` (laço com polling configurável, encerramento limpo em SIGTERM). Novo serviço `worker` no `docker-compose.yml`, mesma imagem do backend, `depends_on` o banco saudável. Relógio injetável para testes das tentativas e do prazo de reserva.

**10. Logs.** Logger `saudia.ai` e `saudia.jobs` registram só `provider`, `model`, `result`, duração, `job_id`, `type`, `status`. Nenhum campo recebe prompt, anexo, resposta, payload ou chave; testes de log (como no Fase 1/2) verificam strings reconhecíveis.

## Risks / Trade-offs

- [As APIs dos provedores mudam] → adaptadores pequenos e isolados, testes de contrato por HTTP simulado, e conferência da documentação atual na implementação; sem fallback automático.
- [Sem chave real, o comportamento real não é exercitado] → o teste de conexão (`POST …/test`) valida cada adaptador de ponta a ponta quando o Daniel tiver um provedor; documentar como verificar manualmente.
- [`SECURITY DEFINER` é uma superfície sensível] → função mínima, `search_path` fixo, só `EXECUTE` para o papel da aplicação, teste de que ela não devolve payload nem conteúdo.
- [Polling consome banco] → intervalo configurável e `SKIP LOCKED`; aceitável no piloto, revisar se crescer.
- [Chave Fernet única na configuração] → perder a chave inutiliza as credenciais (o profissional recadastra); rotação de chave fica para a fase de compliance.
- [`base_url` do provedor compatível pode apontar a destinos internos (SSRF)] → validar esquema, recusar `http` fora de loopback/privados e não seguir redirecionamentos; é a chave do próprio profissional, mas o servidor faz a requisição.

## Migration Plan

Migração 0004 cria `ai_credentials`, `jobs` e a função `claim_next_job()` com RLS e permissões do papel `saudia_app`; `downgrade` remove tudo. Nenhum dado existente muda. `docker compose up` passa a subir o `worker`. Reverter: `alembic downgrade 0003` e remover o serviço.

## Open Questions

- Resolvido: `max_attempts` padrão 3 por tarefa; espera base (30 s), prazo de reserva (300 s) e polling (2 s) vêm de `JOB_BACKOFF_SECONDS`, `JOB_LOCK_SECONDS` e `JOB_POLL_SECONDS`.
- Resolvido: o provedor `openai_compatible` exige `base_url` (sem padrão implícito).
