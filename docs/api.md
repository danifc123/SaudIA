# Referência da API

API REST do backend (FastAPI). **É privada**: não há API pública nem SDK. Esta referência vem da leitura dos routers e schemas em `backend/app/modules/*/routers|schemas/` e `backend/app/shared/jobs/router.py` (estado de 2026-12-14). **Nenhum endpoint foi chamado nesta sessão**; os exemplos são ilustrativos, com dados fictícios, e as respostas de erro vêm do código dos routers.

O FastAPI também gera a documentação interativa (`/docs`, `/openapi.json`) por padrão. Não verifiquei se ela está habilitada no ambiente de produção.

## Convenções

| Item | Valor |
|---|---|
| Prefixo | `/api/v1/...` (exceto `GET /health`) |
| Formato | JSON (exceto upload de modelo, `multipart/form-data`, e download do PDF) |
| Autenticação | `Authorization: Bearer <access_token>`. Sem token, inválido, expirado ou conta suspensa: `401` com `{"detail": "Não autenticado"}` e `WWW-Authenticate: Bearer` |
| Autorização | Papel errado: `403` com `{"detail": "Acesso negado"}`. Rotas clínicas (pacientes, modelos, Drive, credencial de IA, tarefas) exigem o papel `profissional`; o **admin recebe 403** nelas |
| Erro | `{"detail": "<mensagem em pt-BR>"}` |
| Erro de validação | `422` com `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`. O valor enviado **não** é repetido (pode ser sensível) |
| Banco indisponível | `503` com `{"detail": "Serviço indisponível"}` |
| Paginação | `limit` (1 a 200, padrão 50) e `offset` (≥ 0, padrão 0) nas listagens que a têm |
| Recurso de outro dono | `404`, igual ao inexistente (a RLS e o filtro por dono não distinguem) |

Os IDs são UUID. Datas e horas em ISO 8601.

## Saúde

### `GET /health`

Informa que o processo está no ar, sem tocar no banco. Sem autenticação.

`200` → `{"status": "ok"}`

## Autenticação: `/api/v1/auth`

Login em etapas. A senha correta **não** emite tokens de sessão: devolve um `challenge_token` e o próximo passo.

```text
POST /login ──► status = password_change_required ──► POST /password/change-required ─┐
            ├─► status = mfa_enrollment_required ──► POST /2fa/enroll ► POST /2fa/confirm (abre a sessão)
            └─► status = mfa_required ───────────► POST /login/2fa (abre a sessão)
```

| Método e rota | Corpo | Sucesso | Erros |
|---|---|---|---|
| `POST /login` | `{"email", "password"}` | `200` `{"status", "challenge_token"}` | `401` "Credenciais inválidas" (qualquer falha: conta inexistente, senha errada, bloqueada ou suspensa; sem distinguir o motivo) |
| `POST /password/change-required` | `{"challenge_token", "new_password"}` | `200` `{"status", "challenge_token"}` (próxima etapa) | `401` "Credenciais inválidas" (desafio inválido); `422` senha fraca (mínimo 12 caracteres) ou igual à atual |
| `POST /2fa/enroll` | `{"challenge_token"}` | `200` `{"secret", "otpauth_uri"}` (para gerar o QR code) | `401` |
| `POST /2fa/confirm` | `{"challenge_token", "code"}` | `200` `{"access_token", "token_type", "expires_in", "recovery_codes": [...]}`. Define o cookie do refresh token. Os 8 códigos de recuperação **só aparecem aqui** | `401` |
| `POST /login/2fa` | `{"challenge_token", "code"}` (código TOTP ou de recuperação) | `200` `{"access_token", "token_type": "bearer", "expires_in"}`. Define o cookie do refresh token | `401` |
| `POST /refresh` | — (usa o cookie `refresh_token`) | `200` `{"access_token", "token_type", "expires_in"}`. Regrava o cookie | `401` "Sessão inválida" |
| `POST /logout` | — (usa o cookie) | `204`. Revoga a sessão e apaga o cookie | — |

O cookie `refresh_token`: `HttpOnly`, `SameSite=Strict`, `Path=/api/v1/auth`, `Secure` em produção, validade `REFRESH_TOKEN_DAYS` (padrão 7). Falhas repetidas contam para o bloqueio (5 falhas, 15 min, valores padrão).

Exemplo (dados fictícios):

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "profissional@exemplo.test", "password": "senha-ficticia-longa"}'
# 200 {"status": "mfa_required", "challenge_token": "<jwt>"}
```

## Contas: `/api/v1/users`

Todas exigem `Authorization` de **admin**, exceto `POST /me/password` (qualquer usuário autenticado). O corpo recusa campos desconhecidos. As respostas de conta (`UserResponse`) trazem `id`, `email`, `name`, `role`, `status`, `totp_enabled` e **nunca** hash, segredo 2FA ou tokens.

| Método e rota | Propósito | Corpo | Sucesso | Erros |
|---|---|---|---|---|
| `POST /users` | Cria um profissional com senha temporária (troca e 2FA no primeiro login). O papel é sempre profissional | `{"email", "name", "temporary_password"}` (`email` até 320 caracteres e formato `a@b.c`; `name` 1 a 200) | `201` `UserResponse` | `409` "E-mail já cadastrado"; `422` senha fraca |
| `GET /users` | Lista as contas (só dados cadastrais e de status) | — | `200` `[UserResponse]` | — |
| `GET /users/{user_id}` | Consulta uma conta | — | `200` | `404` "Conta não encontrada" |
| `POST /users/{user_id}/suspend` | Suspende a conta e revoga suas sessões | — | `200` | `404`; `409` "O admin não pode suspender a si mesmo" |
| `POST /users/{user_id}/reactivate` | Reativa a conta | — | `200` | `404` |
| `POST /users/{user_id}/reset-password` | Define nova senha temporária, revoga sessões e exige troca no próximo login | `{"temporary_password"}` | `200` | `404`; `422` |
| `POST /users/{user_id}/reset-2fa` | Invalida o 2FA de um profissional | — | `200` | `404`; `403` "O 2FA de um admin só é redefinido pela CLI" |
| `POST /users/me/password` | Troca a própria senha e revoga as demais sessões | `{"current_password", "new_password"}` | `204` | `401` "Senha atual incorreta"; `422` |

## Credencial de IA: `/api/v1/ai-credential`

Papel `profissional`. Uma credencial por profissional. **A chave de API nunca é devolvida.**

| Método e rota | Propósito | Corpo | Sucesso | Erros |
|---|---|---|---|---|
| `PUT /ai-credential` | Cadastra ou substitui a credencial | `{"provider" (1 a 30), "model" (1 a 100), "api_key" (1 a 500), "base_url"? (até 300)}` | `200` `{"provider", "model", "base_url", "masked_key": "••••abcd", "updated_at"}` | `422` provedor desconhecido ou `base_url` fora das regras |
| `GET /ai-credential` | Consulta, sem a chave | — | `200` (mesmo formato) | `404` "Credencial de IA não cadastrada" |
| `DELETE /ai-credential` | Remove a credencial e a chave cifrada | — | `204` | `404` |
| `POST /ai-credential/test` | Testa a conexão com uma chamada mínima, sem dado clínico | — | `200` `{"ok": bool, "error": string ou null}` | `404` |

Provedores aceitos: ver [arquitetura.md](arquitetura.md). `base_url` aceita `https`, ou `http` só para `localhost`, nomes internos e IPs privados (verificado em `validate_base_url`).

## Pacientes: `/api/v1/patients`

Papel `profissional`. Cada profissional só enxerga os seus pacientes (RLS + filtro por dono). A entrada recusa campos extras (por exemplo CPF ou `owner_id`); a resposta **nunca** traz o dono.

`PatientResponse`: `{"id", "name", "identification_number", "birth_date", "archived_at"}`.

| Método e rota | Propósito | Entrada | Sucesso | Erros |
|---|---|---|---|---|
| `POST /patients` | Cadastra um paciente | `{"name" (1 a 200), "identification_number"? (até 20), "birth_date"?}` | `201` | `422` (inclui data de nascimento no futuro, segundo o design `patients-rls`); `409` "Já existe um paciente com este nome e número de identificação" |
| `GET /patients` | Lista por nome | Query: `q` (até 200, contém, sem diferenciar caixa), `include_archived` (padrão `false`), `limit`, `offset` | `200` `[PatientResponse]` | — |
| `GET /patients/{patient_id}` | Consulta | — | `200` | `404` "Paciente não encontrado" |
| `PATCH /patients/{patient_id}` | Altera só os campos enviados (`name` não pode ser nulo) | Campos opcionais do cadastro | `200` | `404`; `422`; `409` |
| `POST /patients/{patient_id}/archive` | Arquiva | — | `200` | `404` |
| `POST /patients/{patient_id}/unarchive` | Desarquiva | — | `200` | `404` |
| `DELETE /patients/{patient_id}` | Exclui **definitivamente** um paciente arquivado | — | `204` | `404`; `409` "Arquive o paciente antes de excluí-lo definitivamente" |

Exemplo (dados fictícios):

```bash
curl -X POST http://localhost:8000/api/v1/patients \
  -H "Authorization: Bearer $ACCESS_TOKEN" -H "Content-Type: application/json" \
  -d '{"name": "Maria Exemplo", "identification_number": "0123"}'
```

## Modelos de laudo: `/api/v1/templates`

Papel `profissional`. Estados do modelo: `importing`, `review`, `confirmed`, `failed` (ver [modelo-de-dados.md](modelo-de-dados.md)). A extração da estrutura pela IA roda no worker, nunca na requisição.

| Método e rota | Propósito | Entrada | Sucesso | Erros |
|---|---|---|---|---|
| `POST /templates` | Envia o PDF do modelo e enfileira a extração | `multipart/form-data`: `file` (PDF), `name` (até 120), `declaration` (boolean; **deve ser `true`**: declara que o PDF não contém dado de paciente) | `202` `{"template_id", "job_id", "status"}` | `422` sem declaração, arquivo que não é PDF, acima de 10 MB, acima de 10 páginas, ilegível ou protegido; `409` sem credencial de IA cadastrada, ou nome já existente |
| `POST /templates/{template_id}/reimport` | Repete a extração a partir do PDF original guardado | — | `202` (mesmo formato) | `404`; `409` PDF original não existe mais, ou já está importando, ou sem credencial de IA |
| `GET /templates` | Lista (sem a estrutura) | Query: `status` (um dos estados), `limit`, `offset` | `200` `[{"id", "name", "status", "page_count", "error_code", "confirmed_at", "created_at", "updated_at", "has_original"}]` | — |
| `GET /templates/{template_id}` | Consulta com a estrutura (`content`) | — | `200` | `404` "Modelo não encontrado" |
| `PATCH /templates/{template_id}` | Altera o nome e/ou a estrutura. Editar a estrutura devolve o modelo para `review` | `{"name"?, "content"?}` | `200` | `404`; `409` só pode editar em `review` ou `confirmed`, ou nome já existente; `422` estrutura inválida |
| `POST /templates/{template_id}/confirm` | Confirma o modelo revisado | — | `200` | `404`; `409` só um modelo em `review` pode ser confirmado |
| `GET /templates/{template_id}/original` | Baixa o PDF original descriptografado (`Cache-Control: no-store`, arquivo `original.pdf`) | — | `200` `application/pdf` | `404`; `409` não foi possível ler o PDF guardado |
| `DELETE /templates/{template_id}/original` | Apaga só o PDF original | — | `204` | `404` |
| `DELETE /templates/{template_id}` | Exclui o modelo, a estrutura e o PDF | — | `204` | `404` |

O formato da estrutura (`content`) está em `backend/app/modules/templates/schemas/structure.py` (página, estilos, blocos, campos `fixed` e `variable`; limites de 200 blocos, 100 campos e 5000 caracteres por texto). Detalhar cada campo aqui duplicaria o código; use o arquivo como referência.

## Google Drive: `/api/v1/integrations/google-drive`

Papel `profissional`, exceto o `callback`. Somente leitura (escopo `drive.readonly`). Sem as variáveis `GOOGLE_*`, as rotas que dependem do app OAuth respondem `503` "Integração com o Drive indisponível" (ver [configuracao.md](configuracao.md)). Falha do Google vira `502` com um código padronizado, sem a mensagem original.

| Método e rota | Propósito | Entrada | Sucesso | Erros |
|---|---|---|---|---|
| `POST /authorization` | Devolve a URL de autorização do Google | — | `200` `{"authorization_url"}` | `503` |
| `GET /callback` | Retorno do Google. **Sem login**: o profissional é identificado pelo `state` assinado | Query: `state`, `code`, `error` | `303` redireciona para `FRONTEND_URL?drive=connected` ou `?drive=error`, sem detalhes | `503` se não configurado |
| `GET ` (raiz) | Estado da conexão, da pasta e da última sincronização | — | `200` `{"status", "folder_id", "folder_name", "last_sync_at", "last_sync_status", "last_error_code", "identified_files", "unidentified_files"}` (`status` é `not_connected` sem conexão) | — |
| `DELETE ` (raiz) | Desconecta: revoga o acesso e apaga a conexão e o índice de arquivos | — | `204` | — |
| `GET /folders` | Lista pastas do Drive (raiz ou dentro de `parent`) | Query: `parent` (ID do Drive: letras, números, `_`, `-`; até 100) | `200` `[{"id", "name"}]` | `409` conecte o Drive antes; `502` |
| `PUT /folder` | Define a pasta sincronizada, conferindo que existe | `{"folder_id"}` | `200` (estado da conexão) | `409`; `422` "Pasta não encontrada no Drive"; `502` |
| `POST /sync` | Enfileira a sincronização | — | `202` `{"job_id"}` | `503`; `409` conecte o Drive, escolha a pasta antes, ou já há sincronização em andamento |
| `GET /files` | Lista os arquivos indexados (só metadados) | Query: `association` (`identified` ou `unidentified`), `patient_id`, `limit`, `offset` | `200` `[{"id", "name", "size_bytes", "modified_at", "patient_id", "association_source", "unidentified_reason"}]` | — |
| `PUT /files/{file_id}/patient` | Associa manualmente o arquivo a um paciente do profissional | `{"patient_id"}` | `200` | `404` arquivo ou paciente não encontrado |
| `DELETE /files/{file_id}/patient` | Desfaz a associação (a regra automática não a refaz) | — | `200` | `404` |

A rota "raiz" é `/api/v1/integrations/google-drive` com `GET` e `DELETE`.

Regra do nome do arquivo: ver [modelo-de-dados.md](modelo-de-dados.md#drive_files). A IA nunca decide o dono de um arquivo; arquivos fora do padrão ficam como "não identificados" até o profissional associá-los.

## Tarefas: `/api/v1/jobs`

### `GET /api/v1/jobs/{job_id}`

Papel `profissional`. Consulta o estado de uma tarefa do próprio profissional (por exemplo, a importação de um modelo ou a sincronização do Drive).

`200` → `{"id", "type", "status", "attempts", "result", "error_code", "created_at"}`. `status` é `pending`, `running`, `succeeded` ou `failed`. O payload de entrada **não** é exposto.

`404` "Tarefa não encontrada" (inexistente ou de outro dono).

## Fora desta referência

- Não existem rotas para laudos (geração, editor, exportação), `compliance` ou `organizations`: esses módulos ainda não foram implementados (ver [arquitetura.md](arquitetura.md#alvo-ainda-nao-implementado)).
- Não verifiquei limites de taxa (rate limiting): `[PERGUNTA: há rate limit planejado? Não encontrei nenhum no código.]`
