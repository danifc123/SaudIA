# Configuração e variáveis de ambiente

A configuração do backend vem **somente de variáveis de ambiente** (`backend/app/config.py`, classe `Settings`). Localmente o `docker-compose.yml` lê o arquivo `.env` (`env_file: .env`) para os três serviços.

> **Segurança.** O `.env` nunca é commitado (está no `.gitignore`). Este documento lista nomes, tipos e regras; **não contém valores reais**. Os valores de [`.env.example`](../.env.example) são exemplos locais e contêm o marcador `change-me`, que o backend recusa em produção.

## Primeiros passos

```powershell
Copy-Item .env.example .env
```

Depois ajuste os valores localmente. (Comando de cópia: não executado nesta sessão.)

## Variáveis

Legenda de "Obrigatória": **sim** = o processo não sobe sem ela (`ConfigurationError` citando só o nome da variável).

### Banco de dados

| Variável | Obrigatória | Padrão | Usada por | Descrição |
|---|:-:|---|---|---|
| `POSTGRES_USER` | sim (Compose) | — | serviço `db` | Usuário criado no PostgreSQL |
| `POSTGRES_PASSWORD` | sim (Compose) | — | serviço `db` | Senha do usuário. Em produção use valor forte e próprio |
| `POSTGRES_DB` | sim (Compose) | — | serviço `db` | Nome do banco |
| `DATABASE_URL` | sim | — | API, worker, Alembic | URL SQLAlchemy (driver `postgresql+psycopg`). Dentro do Compose o host do banco é `db` |
| `TEST_DATABASE_URL` | só para testes de integração | — | `pytest` | URL do PostgreSQL de teste, acessada da máquina host (o Compose publica a porta `5433`). Sem ela os testes de integração falham com a mensagem "Defina TEST_DATABASE_URL" |

Verificado: `docker-compose.yml` publica `5433:5432` para o `db`; `tests/integration/conftest.py` exige `TEST_DATABASE_URL`.

### Segurança

| Variável | Obrigatória | Padrão | Descrição |
|---|:-:|---|---|
| `JWT_SECRET` | sim | — | Segredo de assinatura dos JWT (HS256) |
| `ENCRYPTION_KEY` | sim | — | Chave Fernet (cifra a chave de API de IA, o segredo TOTP, o token OAuth do Drive e o PDF original do modelo). Perder a chave inutiliza esses dados cifrados |
| `ENVIRONMENT` | não | `development` | Só o valor exato `production` liga o modo produção |

Regras em produção (`ENVIRONMENT=production`), verificadas em `config.py`:

- `JWT_SECRET` e `ENCRYPTION_KEY` com menos de 32 caracteres, ou contendo `change-me`, **impedem a subida** (`Segredo fraco ou de exemplo em produção`).
- O cookie do refresh token passa a ter o flag `Secure`.
- O provedor de IA `fake` deixa de ser aceito.

[PERGUNTA: qual o procedimento aprovado para gerar e guardar `ENCRYPTION_KEY` e `JWT_SECRET` em produção (gerenciador de segredos, rotação)? O design `ai-foundation` diz que a rotação de chave fica para a fase de `compliance`.]

### Sessão e login (opcionais, sem entrada no `.env.example`)

Existem em `Settings` com estes padrões; podem ser sobrescritas por variável de ambiente de mesmo nome em maiúsculas (comportamento padrão do `pydantic-settings`; inferido, não testei).

| Variável | Padrão | Descrição |
|---|---|---|
| `ACCESS_TOKEN_MINUTES` | `15` | Validade do access token |
| `REFRESH_TOKEN_DAYS` | `7` | Validade do refresh token |
| `CHALLENGE_TOKEN_MINUTES` | `5` | Validade do token temporário das etapas de login |
| `MAX_FAILED_ATTEMPTS` | `5` | Falhas de senha antes do bloqueio |
| `LOCKOUT_MINUTES` | `15` | Duração do bloqueio |

### Fila de tarefas (opcionais)

| Variável | Padrão | Descrição |
|---|---|---|
| `JOB_POLL_SECONDS` | `2` | Espera do worker quando a fila está vazia |
| `JOB_LOCK_SECONDS` | `300` | Prazo da reserva de uma tarefa; vencido, outra execução pode retomá-la |
| `JOB_BACKOFF_SECONDS` | `30` | Espera base entre tentativas (dobra a cada tentativa) |

### Google Drive (opcionais; sem elas a integração responde 503)

| Variável | Padrão | Descrição |
|---|---|---|
| `GOOGLE_CLIENT_ID` | vazio | ID do app OAuth criado no Google Cloud |
| `GOOGLE_CLIENT_SECRET` | vazio | Segredo do app OAuth |
| `GOOGLE_REDIRECT_URI` | vazio (o exemplo aponta para `http://localhost:8000/api/v1/integrations/google-drive/callback`) | URL de retorno cadastrada no Google |
| `FRONTEND_URL` | `http://localhost:5173` | Para onde o callback redireciona o navegador, com `?drive=connected` ou `?drive=error` |

A integração só é considerada configurada quando as **três** variáveis `GOOGLE_*` existem (`google_drive_configured`). Sem isso: as rotas `authorization`, `callback` e `sync` respondem 503 e o worker **não registra** o executor de sincronização. O escopo OAuth pedido é `https://www.googleapis.com/auth/drive.readonly` (verificado em `google_drive_client.py`).

[PERGUNTA: o `AGENTS.md` (seção 10) lista o escopo do Drive como decisão pendente. O código já fixa `drive.readonly`. Esse é o escopo decidido?]

## Portas locais (Compose)

| Serviço | Porta no host | Observação |
|---|---|---|
| `db` | `5433` | A `5432` costuma estar ocupada no host (comentário no `.env.example`) |
| `backend` | `8000` | Uvicorn, sem log de acesso do próprio servidor (`--no-access-log`; o app tem o seu log de acesso sem query string) |
| `worker` | — | Sem porta; mesmo código do backend |

A porta `5173` de `FRONTEND_URL` é a padrão do servidor de desenvolvimento do Vite (inferido; `vite.config.ts` não a fixa).
