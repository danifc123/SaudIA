# Design

## Context

Veja `proposal.md` (Why). As fases anteriores entregaram: o padrão de módulo (`models/ schemas/ routers/ services/ repositories/`), RLS por dono (`bind_current_user`, papel `saudia_app`), `PatientService` (pacientes ativos, arquivados, nome único por dono + número), a fila `shared/jobs` (`JobService.enqueue`, executores sob a RLS do dono, `RetryableJobError`, o contrato "o que o executor grava é desfeito se ele levantar") e `shared/crypto` (Fernet). `httpx` já é dependência de runtime e os adaptadores de IA já usam `httpx.Client` injetável com `MockTransport` nos testes. O módulo `integrations` ainda não existe.

Restrições vindas do `AGENTS.md`: Drive somente leitura; arquivos fora da convenção vão para "não identificados" e a IA nunca decide o dono; tarefas que leem o Drive rodam na fila; admin não vê dado clínico; nada de nome de paciente em log. Decisão da exploração: escopo `drive.readonly` (escopo restrito do Google) e **não guardar o conteúdo dos arquivos**.

## Goals / Non-Goals

**Goals:**
- Conectar o Drive do profissional por OAuth, com o token protegido, e manter um índice de metadados dos PDFs de uma pasta, ligado aos pacientes dele por regra determinística.
- Falhas com código padronizado e sem dado sensível em log, resposta ou fila.
- O escopo do Google ficar isolado em uma constante, para trocá-lo depois sem mexer no restante.

**Non-Goals:**
- Baixar conteúdo (a fase `reports` baixa sob demanda), recursão em subpastas, tipos que não sejam PDF, sincronização periódica e correspondência aproximada de nomes.
- Uma interface genérica de "fonte de dados": só há o Drive, e uma abstração agora seria camada por precaução (`AGENTS.md` §11).

## Decisions

**1. Módulo `integrations` com duas tabelas.**
- `drive_connections`: `id`, `owner_id` (FK `users`, CASCADE, **único**), `status` (`pending|connected|needs_reconnect`, com CHECK), `encrypted_refresh_token` (Text, nulo enquanto `pending`), `oauth_nonce_hash` e `oauth_nonce_expires_at` (nulos), `folder_id` e `folder_name` (nulos), `last_sync_at`, `last_sync_status` (`ok|failed`, nulo), `last_error_code`, `sync_job_id` (referência sem FK), timestamps.
- `drive_files`: `id`, `owner_id` (FK `users`, CASCADE), `drive_file_id`, `name` (500), `size_bytes`, `modified_at`, `patient_id` (FK `patients`, **ON DELETE SET NULL**), `association_source` (`auto|manual`, nulo), `unidentified_reason` (`invalid_name|patient_not_found|ambiguous|unlinked`, nulo quando há paciente), timestamps; **único** `(owner_id, drive_file_id)`; CHECKs dos valores.
- Ambas com RLS `ENABLE`+`FORCE` e a política por dono da 0003; migração 0006 (`down_revision = "0005"`). A FK para `patients` está só no esquema; o módulo `integrations` não lê a tabela de pacientes, usa o `PatientService`.
- O nome do arquivo (que traz o nome do paciente) fica só em `drive_files`, sob RLS, e nunca em log.
- Quando um paciente é excluído, a FK zera `patient_id`. A resposta da API mostra "não identificado" com o motivo `patient_not_found` quando `patient_id` é nulo e o motivo está vazio, sem precisar de gatilho.

**2. OAuth de servidor web, sem sessão no callback.**
- `POST /authorization` (profissional) gera um estado: JWT assinado com `JWT_SECRET` (PyJWT, já usado no `identity`), com `sub` = id do profissional, `purpose = "drive_oauth"`, `jti` aleatório e validade de 10 min. O hash do `jti` e a validade ficam na linha de `drive_connections` (criada como `pending` se não existir). Devolve a URL de `accounts.google.com/o/oauth2/v2/auth` com `scope=drive.readonly`, `access_type=offline`, `prompt=consent` (garante o token de atualização) e `state`.
- `GET /callback?code&state` não tem cabeçalho de autorização (é um redirecionamento do navegador). O service valida a assinatura, a validade e o `purpose`, liga o profissional ao banco (`bind_current_user`), compara o hash do `jti` com o gravado e o apaga (uso único). Só então troca o `code` pelo token. Em qualquer falha (estado ruim, `error=access_denied`, troca recusada) redireciona (303) para `FRONTEND_URL?drive=error`, sem detalhar o motivo; em sucesso, para `FRONTEND_URL?drive=connected`.
- *Alternativa:* guardar o estado só na tabela, sem JWT. Rejeitada: o callback não sabe quem é o dono antes de ler a linha, e a RLS esconderia a linha.
- Reconectar com a conexão já existente troca o token, mantém a pasta e volta o estado para `connected`.

**3. `GoogleDriveClient` com `httpx`, sem SDK do Google.** Classe em `integrations/services` com `exchange_code`, `refresh_access_token`, `revoke`, `get_folder`, `list_folders(parent)` e `list_pdfs(folder_id)` (`files.list` com `'<id>' in parents and trashed = false and mimeType = 'application/pdf'`, `fields=nextPageToken,files(id,name,size,modifiedTime)`, `pageSize=1000`, `supportsAllDrives=true`, paginação por `pageToken`). `httpx.Client` injetável (testes com `MockTransport`), timeouts explícitos, nenhuma chamada com `alt=media`. *Alternativa:* `google-api-python-client`, que traz muitas dependências, é difícil de simular e não ajuda em nada além do que a REST simples já faz. Mapeamento de erros, no padrão de `AIError` (`code` e `retryable`): `invalid_grant`/401 → `drive_authorization_revoked` (permanente); 404 ou 403 de permissão → `drive_folder_not_found` (permanente); 429 ou 403 de limite de uso → `drive_rate_limit` (repetível); 5xx e timeout → `drive_unavailable` (repetível). O corpo da resposta do Google nunca vira mensagem. O escopo fica na constante `DRIVE_SCOPE`.

**4. Token.** O token de atualização é gravado com `shared/crypto.encrypt` (mesma chave do resto) e nunca sai do banco; o token de acesso é pedido a cada tarefa e só existe em memória. Resposta, log e payload nunca o contêm. Se o Google responder `invalid_grant`, o executor grava `needs_reconnect` + `drive_authorization_revoked`.

**5. Sincronização `drive.sync` na fila.**
- `POST /sync` (profissional) trava a linha da conexão (`SELECT ... FOR UPDATE`, mesma lição de corrida da Fase 3b), exige `connected` e pasta escolhida (409 caso contrário), consulta `JobService.get(sync_job_id)` e recusa com 409 se a tarefa ainda estiver pendente ou em andamento; senão enfileira `drive.sync` com payload vazio (a tarefa já carrega o dono) e grava o `sync_job_id`.
- Executor (registrado em `app/worker.py` com as credenciais do Google e a chave de criptografia): renova o token de acesso, lista **todas** as páginas em memória (limite `MAX_FILES = 5000`, acima disso `drive_folder_too_large`), e só então aplica tudo de uma vez: `upsert` por `drive_file_id`, associação automática dos que não são `manual`, remoção dos que sumiram e atualização de `last_sync_*`. Como a listagem completa vem antes de qualquer gravação, um erro no meio nunca deixa o índice pela metade.
- Contrato com o runner (igual ao `template.import`): erro repetível com tentativas sobrando levanta `RetryableJobError` (nada gravado); erro permanente ou última tentativa **grava** `last_sync_status=failed` + `last_error_code` e retorna normalmente. Conexão ausente ou não `connected` retorna `{"status": "skipped"}`.

**6. Associação automática, determinística e pura.**
- `parse_file_name(name)` (função pura em `services/file_names.py`): exige extensão `.pdf` (sem diferenciar caixa), divide no **último** " - " e só trata o sufixo como número se for só dígitos; caso contrário o nome inteiro é o nome do paciente. Nome vazio → `invalid_name`.
- Para casar com pacientes, `integrations` chama `PatientService.active_by_name()`, método **público novo** de `patients` que, em **uma consulta por sincronização**, agrupa os pacientes ativos do dono pelo nome normalizado e em minúsculas (mesmo critério do índice único); `integrations` casa cada arquivo em memória: com número, exige o número igual; sem número, considera todos com o nome. Uma correspondência → associa; zero → `patient_not_found`; duas ou mais → `ambiguous`. Sem similaridade, sem acento aproximado e sem IA.
- *Alternativa:* correspondência aproximada (distância de edição). Rejeitada: um falso positivo liga o laudo ao paciente errado, o que é pior que cair em "não identificados".
- Regra de prioridade: linhas com `association_source = "manual"` nunca são tocadas pela regra automática. Desfazer a associação grava `patient_id = NULL`, `association_source = "manual"` e motivo `unlinked` ("associação desfeita"), para a regra não reassociar.

**7. Associação manual.** `PUT /files/{id}/patient` chama `PatientService.get(patient_id)` (que já devolve 404 igual ao inexistente para paciente de outro dono) e grava `manual`; `DELETE /files/{id}/patient` desfaz. Arquivo de outro dono: 404 idêntico ao inexistente, como nas fases anteriores.

**8. API.** Prefixo `/api/v1/integrations/google-drive`, só profissional (admin 403), exceto o `callback`:
`POST /authorization`, `GET /callback`, `GET ""` (estado), `DELETE ""` (desconectar), `GET /folders?parent=`, `PUT /folder`, `POST /sync`, `GET /files?association=identified|unidentified&patient_id=&limit=&offset=`, `PUT|DELETE /files/{id}/patient`. Um teste varre as rotas e exige que todas, menos `callback`, dependam do service ligado ao banco (como nos routers anteriores). Sem as variáveis do Google, `authorization`, `callback`, `folders`, `folder` e `sync` respondem 503; `GET ""` e `DELETE ""` continuam funcionando.

**9. Desconexão.** Revoga o token no Google (melhor esforço: falha só gera log com o código) e, na mesma transação, apaga `drive_files` do dono e a linha da conexão. O que foi apagado no Drive pelo usuário não é tocado (somente leitura).

**10. Configuração.** `Settings` ganha `google_client_id`, `google_client_secret`, `google_redirect_uri` (todos opcionais) e `frontend_url` (padrão local de desenvolvimento). `google_drive_configured` é verdadeiro quando os três primeiros existem. Os valores entram no `.env.example` como exemplos vazios e nunca no repositório.

**11. Logs.** Logger `saudia.integrations` com evento, `owner`/`connection`, estado e código de erro. Nunca nomes de arquivo ou de paciente, tokens, `code`, `state` ou respostas do Google. Testes com textos reconhecíveis cobrem sucesso e falha.

## Risks / Trade-offs

- [`drive.readonly` é escopo restrito] → na piloto, app em modo de teste; antes de abrir a outras clínicas, verificação do Google e avaliação de segurança (pendência fora do código). O escopo fica numa constante para trocar sem refatorar.
- [O escopo enxerga o Drive inteiro] → a aplicação só consulta a pasta escolhida; os testes garantem que as listagens usam o identificador da pasta e que a única chamada fora dela é a lista de pastas para o seletor (só nome e id).
- [Nome de arquivo é dado de paciente] → só em `drive_files` sob RLS, sem log, apagado na desconexão.
- [Token de atualização em modo de teste pode expirar mais cedo] → tratado como `needs_reconnect`; o frontend vai oferecer reconectar. Validade exata a confirmar na documentação ao configurar o app no Google Cloud.
- [Falso negativo na associação] → o arquivo fica em "não identificados" e o profissional resolve na mão; é o comportamento desejado (nunca adivinhar).
- [Pasta muito grande] → limite de 5000 arquivos com código próprio, em vez de lentidão silenciosa.
- [Callback sem sessão] → estado assinado, curto e de uso único; qualquer falha vira o mesmo redirecionamento de erro, sem detalhes.

## Migration Plan

Migração 0006 cria `drive_connections` e `drive_files` com CHECKs, índices, a FK `SET NULL` para `patients` e RLS por dono. `downgrade` remove as tabelas. Nenhum dado existente muda. O worker precisa reiniciar para registrar o novo executor. Reverter: `alembic downgrade 0005` e reverter o código. Para usar de verdade, criar o app OAuth no Google Cloud (tela de consentimento em modo de teste, o profissional como usuário de teste) e preencher as variáveis de ambiente.

## Open Questions

- Caminho exato do frontend para receber o resultado (`FRONTEND_URL?drive=connected|error` por ora). Ajusta quando a tela existir.
- Se o uso real pedir, a correspondência pode ignorar acentos (extensão `unaccent` do PostgreSQL) numa fase futura; fica fora desta.
