# Modelo de dados

Referência das tabelas do PostgreSQL, extraída dos modelos SQLAlchemy em `backend/app/**/models/` e das migrations `0001` a `0006` (estado de 2026-12-14). **Nada aqui foi conferido contra um banco em execução**: o schema real depende de `make migrate` (não executado nesta sessão).

## Visão rápida

| Tabela | Módulo | Dono (`owner_id`) | RLS | O que guarda |
|---|---|:-:|:-:|---|
| `users` | identity | — | não | Contas (admin e profissional) |
| `refresh_tokens` | identity | — | não | Refresh tokens, só em hash |
| `recovery_codes` | identity | — | não | Códigos de recuperação do 2FA, só em hash |
| `ai_credentials` | identity | sim | sim | Credencial de IA do profissional (chave cifrada) |
| `patients` | patients | sim | sim | Pacientes do profissional (cadastro mínimo) |
| `jobs` | shared/jobs | sim | sim | Fila de tarefas em segundo plano |
| `templates` | templates | sim | sim | Modelos de laudo e PDF original cifrado |
| `drive_connections` | integrations | sim | sim | Conexão com o Google Drive |
| `drive_files` | integrations | sim | sim | Índice de metadados dos PDFs da pasta |

RLS (verificado nas migrations `0003` a `0006`): `ENABLE` e `FORCE ROW LEVEL SECURITY`, política `<tabela>_owner_isolation` `FOR ALL` com `USING` e `WITH CHECK` iguais a `owner_id = nullif(current_setting('app.current_user_id', true), '')::uuid`. As tabelas de identidade (`users`, `refresh_tokens`, `recovery_codes`) **não** têm RLS: são acessadas na autenticação, antes de haver profissional logado.

## `users`

`backend/app/modules/identity/models/user.py`

| Coluna | Tipo | Observação |
|---|---|---|
| `id` | uuid, PK | |
| `email` | varchar(320), único | Sempre minúsculo (`ck_users_email_lowercase`) |
| `name` | varchar(200) | |
| `password_hash` | varchar(255) | argon2id |
| `role` | varchar(20) | `admin` ou `profissional` (`ck_users_role`) |
| `status` | varchar(20) | `active` ou `suspended` (`ck_users_status`); padrão `active` |
| `must_change_password` | boolean | Verdadeiro após senha temporária |
| `totp_secret_encrypted` | varchar(255), nulo | Segredo TOTP cifrado |
| `totp_enabled` | boolean | |
| `totp_last_timecode` | integer, nulo | Evita reuso do mesmo código TOTP (inferido do nome; confirme em `two_factor_service.py`) |
| `failed_attempts` | integer | Contador para bloqueio |
| `locked_until` | timestamptz, nulo | Fim do bloqueio |
| `created_at` | timestamptz | |

## `refresh_tokens`

| Coluna | Tipo | Observação |
|---|---|---|
| `id` | uuid, PK | |
| `user_id` | uuid, FK `users.id` (`ON DELETE CASCADE`), indexado | |
| `family_id` | uuid, indexado | Tokens trocados em sequência formam uma família |
| `token_hash` | varchar(64), único | SHA-256 do token |
| `expires_at` | timestamptz | |
| `revoked_at` | timestamptz, nulo | |
| `replaced_by` | uuid, nulo | |
| `created_at` | timestamptz | |

## `recovery_codes`

| Coluna | Tipo | Observação |
|---|---|---|
| `id` | uuid, PK | |
| `user_id` | uuid, FK `users.id` (`CASCADE`), indexado | |
| `code_hash` | varchar(64) | |
| `used_at` | timestamptz, nulo | Uso único |
| `created_at` | timestamptz | |

## `ai_credentials`

| Coluna | Tipo | Observação |
|---|---|---|
| `id` | uuid, PK | |
| `owner_id` | uuid, FK `users.id` (`CASCADE`), **único** | Uma credencial por profissional |
| `provider` | varchar(30) | Nome do provedor (ver [arquitetura.md](arquitetura.md)) |
| `model` | varchar(100) | |
| `base_url` | varchar(300), nulo | Obrigatório para `openai_compatible` |
| `encrypted_api_key` | text | Fernet; nunca devolvida pela API |
| `key_suffix` | varchar(8) | Final da chave, para mascarar |
| `created_at`, `updated_at` | timestamptz | |

## `patients`

`backend/app/modules/patients/models/patient.py`

| Coluna | Tipo | Observação |
|---|---|---|
| `id` | uuid, PK | |
| `owner_id` | uuid, FK `users.id` (`ON DELETE RESTRICT`) | Nunca exposto nem alterável pela API |
| `name` | varchar(200) | |
| `identification_number` | varchar(20), nulo | Opcional; desambigua homônimos |
| `birth_date` | date, nulo | |
| `archived_at` | timestamptz, nulo | Arquivado quando preenchido |
| `created_at`, `updated_at` | timestamptz | |

Índice único `uq_patients_owner_name_identification` em `(owner_id, lower(name), coalesce(identification_number, ''))`: dois pacientes do mesmo profissional não podem ter o mesmo nome (sem diferenciar maiúsculas) e o mesmo número; a ausência de número conta como valor. Vale entre ativos e arquivados.

## `jobs`

`backend/app/shared/jobs/models.py`

| Coluna | Tipo | Observação |
|---|---|---|
| `id` | uuid, PK | |
| `owner_id` | uuid, FK `users.id` (`CASCADE`) | |
| `type` | varchar(100) | Ex.: `template.import` |
| `payload` | jsonb | Identificadores, nunca conteúdo clínico (regra do design `ai-foundation`) |
| `status` | varchar(20) | `pending`, `running`, `succeeded`, `failed` (`ck_jobs_status`) |
| `attempts`, `max_attempts` | integer | `max_attempts` padrão 3 ao enfileirar |
| `run_after` | timestamptz | Não executa antes |
| `locked_until` | timestamptz, nulo | Reserva do worker |
| `result` | jsonb, nulo | |
| `error_code` | varchar(100), nulo | Código padronizado, sem texto livre |
| `created_at`, `updated_at` | timestamptz | |

Índice `ix_jobs_status_run_after` em `(status, run_after)`. Função SQL `claim_next_job(timestamptz, integer)` (ver [arquitetura.md](arquitetura.md)).

## `templates`

`backend/app/modules/templates/models/template.py`

| Coluna | Tipo | Observação |
|---|---|---|
| `id` | uuid, PK | |
| `owner_id` | uuid, FK `users.id` (`CASCADE`) | |
| `name` | varchar(120) | Único por dono, sem diferenciar maiúsculas (`uq_templates_owner_name`) |
| `status` | varchar(20) | `importing`, `review`, `confirmed`, `failed` (`ck_templates_status`) |
| `content` | jsonb, nulo | Estrutura do modelo (página, estilos, blocos, campos fixos e variáveis) |
| `original_encrypted` | bytea, nulo | PDF original cifrado (Fernet); carregado só quando usado |
| `page_count` | integer | |
| `declared_no_patient_data_at` | timestamptz | Momento da declaração de que o PDF não contém dado de paciente |
| `import_job_id` | uuid, nulo | Tarefa de extração |
| `error_code` | varchar(100), nulo | |
| `confirmed_at` | timestamptz, nulo | |
| `created_at`, `updated_at` | timestamptz | |

Fluxo de estados (verificado nas mensagens de erro dos routers e em `template_service.py`): `importing` → `review` (extração ok) ou `failed`; `review` → `confirmed`; editar a estrutura de um modelo em `review` ou `confirmed` o devolve a `review`; `reimport` volta a `importing`.

## `drive_connections`

`backend/app/modules/integrations/models/drive_connection.py`

| Coluna | Tipo | Observação |
|---|---|---|
| `id` | uuid, PK | |
| `owner_id` | uuid, FK `users.id` (`CASCADE`), **único** | Uma conexão por profissional |
| `status` | varchar(20) | `pending`, `connected`, `needs_reconnect` |
| `encrypted_refresh_token` | text, nulo | Token OAuth do Google, cifrado |
| `oauth_nonce_hash`, `oauth_nonce_expires_at` | varchar(64), timestamptz, nulos | Proteção do `state` do OAuth |
| `folder_id`, `folder_name` | varchar(100), varchar(300), nulos | Pasta escolhida |
| `last_sync_at`, `last_sync_status`, `last_error_code` | timestamptz, varchar(10) (`ok` ou `failed`), varchar(100) | |
| `sync_job_id` | uuid, nulo | |
| `created_at`, `updated_at` | timestamptz | |

## `drive_files`

`backend/app/modules/integrations/models/drive_file.py`. Guarda **só metadados**; o conteúdo do arquivo nunca é guardado (docstring do modelo).

| Coluna | Tipo | Observação |
|---|---|---|
| `id` | uuid, PK | |
| `owner_id` | uuid, FK `users.id` (`CASCADE`) | |
| `drive_file_id` | varchar(100) | Único por dono (`uq_drive_files_owner_file`) |
| `name` | varchar(500) | Nome do arquivo no Drive |
| `size_bytes` | bigint, nulo | |
| `modified_at` | timestamptz, nulo | |
| `patient_id` | uuid, FK `patients.id` (`ON DELETE SET NULL`), nulo | Sem valor = "não identificado" |
| `association_source` | varchar(10), nulo | `auto` ou `manual` |
| `unidentified_reason` | varchar(30), nulo | `invalid_name`, `patient_not_found`, `ambiguous`, `unlinked` |
| `created_at`, `updated_at` | timestamptz | |

Índice `ix_drive_files_owner_patient` em `(owner_id, patient_id)`.

Regra de nome de arquivo (verificado em `services/file_names.py`): só PDF; o nome é dividido no último ` - `, e o sufixo só vale como número de identificação se tiver apenas dígitos. Ex.: `Maria Exemplo - 0123.pdf` → nome `Maria Exemplo`, número `0123`.

## Migrations

Em `backend/migrations/versions/`. Verificado pelos nomes e pelo conteúdo:

| Revisão | Arquivo | O que faz |
|---|---|---|
| `0001` | `..._baseline.py` | Vazia (ponto de partida) |
| `0002` | `..._identity.py` | `users`, `refresh_tokens`, `recovery_codes` |
| `0003` | `..._patients_rls.py` | Papel `saudia_app`, privilégios, `patients` com RLS |
| `0004` | `..._ai_foundation.py` | `ai_credentials`, `jobs`, função `claim_next_job`, RLS |
| `0005` | `..._templates.py` | `templates` com RLS |
| `0006` | `..._drive_integration.py` | `drive_connections`, `drive_files` com RLS |

Aplicar: `make migrate` (usa `docker compose run --rm --build backend alembic upgrade head`; **não executado nesta sessão**).
