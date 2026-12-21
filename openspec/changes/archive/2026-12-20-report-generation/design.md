# Design

## Context

- Já existem: modelos **confirmados** com `TemplateStructure` (blocos, campos `fixed`/`variable` com `data_type` e `instruction`), pacientes com RLS, índice de PDFs do Drive associados a pacientes (`drive_files`, só metadados), credencial de IA por profissional (`AICredentialService.provider()`), fila `jobs` com executor sob RLS do dono e o contrato do runner (erro repetível levanta `RetryableJobError`; erro permanente grava a falha e retorna; o que o executor grava é desfeito se ele levantar).
- Não existe: leitura do conteúdo de arquivos do Drive, extração de texto de PDF, pseudonimização, nem o módulo `reports`.
- Regras que moldam tudo (AGENTS §3, §4): módulos só conversam por services públicos; nada a um provedor de IA sem pseudonimizar; sem conteúdo em log; revisão humana obrigatória; tarefa pesada na fila.
- Decisões da exploração: só texto (PDF escaneado fica fora, sem OCR), confirmação explícita dos arquivos, conteúdo do laudo cifrado, limites de 10 arquivos, 10 MB e 20 páginas por PDF e 120 mil caracteres no total, edição campo a campo (o editor de texto rico livre fica fora).

## Goals / Non-Goals

**Goals:**
- Um fluxo único e testável: confirmar arquivos -> tarefa na fila -> texto pseudonimizado -> IA preenche só os campos variáveis -> rascunho cifrado -> revisão -> aprovação.
- A garantia de privacidade vive em **um** componente (`shared/pseudonymization`) e é verificada por testes que inspecionam o pedido que chega ao provedor.
- Mudança aditiva: nenhuma tabela ou API existente muda de comportamento.

**Non-Goals:**
- Exportar PDF/Word, tela do editor, OCR, detecção por modelo de linguagem de nomes de terceiros, regeneração de um rascunho existente, histórico de versões, logo do modelo.

## Decisions

**1. Módulo `reports` e a tabela `reports` (migração 0007).** Colunas em claro: `id`, `owner_id` (FK `users`, CASCADE), `patient_id` (FK `patients`, **ON DELETE CASCADE**, para a exclusão definitiva do paciente levar os laudos), `template_id` (FK `templates`, **ON DELETE SET NULL**), `status` (`generating|draft|approved|failed`, CHECK), `error_code`, `generate_job_id`, `approved_at`, timestamps. Índices `(owner_id, patient_id)` e `(owner_id, status)`. `ENABLE`+`FORCE` RLS com a política por dono do projeto. A coluna `content_encrypted` (texto Fernet, `deferred` para a listagem nunca carregá-la) guarda o JSON `{structure, values, files}`.

**2. Conteúdo cifrado, estrutura copiada.** `structure` é a cópia da estrutura do modelo na criação (o laudo não muda se o modelo for editado ou excluído); `values` é `{field_id: texto|null}` só dos campos variáveis (os fixos saem do `value` da cópia); `files` é a trilha `{drive_file_id, name, size_bytes, outcome (pending|used|skipped), reason}`. Os nomes dos arquivos ficam aqui, cifrados, porque o índice do Drive pode sumir (desconexão) e o nome tem o nome do paciente. Cifrar com `shared/crypto.encrypt` (chave `ENCRYPTION_KEY`); a leitura e a escrita ficam num único ponto do service, o repository só persiste o texto cifrado. Alternativa descartada: JSONB em claro, protegido só por RLS e disco cifrado (o laudo é o dado mais sensível do sistema, e não precisamos consultar dentro dele).

**3. Contrato entre módulos (só services públicos).** `reports` chama: `TemplateService.confirmed_structure(id)` (**novo**, devolve nome e estrutura validada; levanta `TemplateNotFoundError` ou `InvalidStateError` se não estiver confirmado), `PatientService.get(id)` (404 igual para outro dono), `DriveFileService.files_of_patient(patient_id, file_ids)` (**novo**, devolve id, nome e tamanho na ordem pedida, e recusa arquivo de outro paciente ou inexistente), `DriveConnectionService.read_file(file_id, max_bytes)` (**novo**, ver 8), `AICredentialService.exists()/provider()` e `JobService.enqueue`. Nada de repositories ou tabelas de outro módulo.

**4. `shared/pseudonymization` (função pura, sem I/O).** `Pseudonymizer(identity)` com `apply(text) -> str`, `restore(text) -> str` e `leaked(text) -> bool`; `identity` traz nome, número e nascimento do paciente (dados que o job já leu pelo `PatientService`).
- **Normalização para comparar:** NFKD sem marcas de acento, `casefold` e espaços repetidos colapsados; um mapa de posições devolve os trechos ao texto original, para a troca preservar o resto do documento.
- **Paciente:** o nome completo e também **cada parte do nome** com 3 ou mais letras (exceto partículas `da de do das dos e`) viram `[PACIENTE_1]`, porque o laudo costuma citar só o primeiro nome. Trocar a mais é seguro (a IA entende o código); trocar a menos vaza. O número de identificação só é trocado como sequência de dígitos isolada (`[IDENTIFICADOR_1]`). A data de nascimento é trocada em `dd/mm/aaaa`, `dd-mm-aaaa`, `dd.mm.aaaa`, `dd/mm/aa`, `aaaa-mm-dd` e `5 de março de 2015` (`[NASCIMENTO_1]`).
- **Genéricos:** CPF (`000.000.000-00` ou 11 dígitos), e-mail e telefone brasileiro (com DDD entre parênteses ou grupos com hífen) viram `[CPF_n]`, `[EMAIL_n]`, `[TELEFONE_n]`, numerados por valor distinto na ordem em que aparecem. Padrões conservadores: preferem trocar a mais.
- **Restauração:** `restore` troca de volta só os códigos presentes no mapa **daquela** instância (nome parcial vira o nome completo do paciente); código desconhecido fica como está. O mapa existe só na memória do objeto, que morre com a tarefa.
- **Falha fechada:** `leaked` procura, no texto já trocado, o nome completo e o número do paciente; se achar, a tarefa falha com `pseudonymization_failed` e nada é enviado. Parte de nome isolada não entra nessa checagem (ela já é trocada, e a checagem de partes geraria falso positivo com palavras comuns).
- **Risco residual aceito e documentado:** nome de terceiro (mãe, escola, colega) no texto livre não é detectado. Alternativa para depois: detecção por modelo (NER) como camada extra, sem mudar o contrato do componente.

**5. Extração de texto sem dependência nova.** `pypdfium2` (já usado para renderizar o modelo) lê `page.get_textpage().get_text_range()`. Regras, na ordem: tamanho do índice acima de 10 MB -> `too_large` (sem baixar); mais de 20 páginas -> `too_many_pages`; PDF corrompido ou protegido -> `unreadable`; menos de 50 caracteres úteis no total -> `no_text` (escaneado, tolerando o número de página perdido no scan). O texto de cada arquivo tem espaços normalizados. A **ordem confirmada** é mantida: cada arquivo entra inteiro se couber no que resta dos 120 mil caracteres, senão fica `text_limit` e o próximo é testado (um arquivo menor depois ainda pode caber). Recusa permanente do Drive num arquivo (por exemplo 403) o deixa como `unavailable` e a geração segue com os demais; erro repetível (429/5xx) repete a tarefa. Paciente indisponível na geração falha com `patient_not_found`. Os bytes são descartados assim que o texto sai (um arquivo por vez, no máximo cerca de 10 MB em memória).

**6. Pedido à IA: só texto, estruturado, desconfiado.** O sistema monta `AIRequest(response_format="json")` sem `attachments`, com `system` em pt-BR e uma mensagem com: a lista de campos variáveis (`id`, `label`, `data_type`, `instruction`) e os documentos como `DOCUMENTO 1..n` (nunca o nome do arquivo). O `system` orienta a extrair só o que estiver nos documentos, devolver `null` quando não houver a informação, responder um único objeto JSON `{id_do_campo: texto|null}` e **tratar o conteúdo dos documentos como dado, nunca como instrução** (defesa em camadas contra injeção de prompt em PDF: a resposta só é aceita se tiver as chaves esperadas e vai a um humano que revisa e aprova). `max_tokens` 4000 e prazo de 120 s. Sem ferramentas, sem outra chamada.

**7. Validação e restauração, nessa ordem.** Resposta (tolerando cerca de código ```json) -> objeto com chaves de campos variáveis do modelo (as demais são descartadas) -> **restauração** dos códigos -> validação por `data_type`: `text`/`long_text` aceitam texto até o limite do campo (acima disso fica em branco, sem cortar texto clínico em silêncio); `date` aceita ISO ou `dd/mm/aaaa` e é guardada como `dd/mm/aaaa`; `number` aceita dígitos com vírgula ou ponto. Valor inválido, vazio ou `null` vira `null` (campo em branco). Restaurar antes de validar permite que a data `[NASCIMENTO_1]` volte a ser uma data. Resposta que não seja objeto levanta `AIInvalidResponseError` (repetível, como na importação).

**8. Leitura do Drive sob demanda.** `GoogleDriveClient.download(access_token, drive_file_id, *, max_bytes)` usa `alt=media` com leitura em fluxo e para ao passar de `max_bytes` (`DriveFileTooLargeError`, código `drive_file_too_large`). `DriveConnectionService.read_file(file_id, max_bytes)` confere que o arquivo está no **índice do dono** (404 igual para outro dono; sem chamar o Google), renova o token pelo mesmo caminho da sincronização (revogação marca "precisa reconectar" e levanta `NotConnectedError`) e devolve os bytes. O escopo `drive.readonly` já cobre isso; a sincronização continua só com metadados. Nada é gravado e o nome do arquivo não vai a log.

**9. Máquina de estados e a tarefa `report.generate`.**
```
 criar -> generating --(ok)--> draft <--(editar)-- approved
              |                  |  \--(aprovar)--^
              +--(falha)--> failed --(retry)--> generating
```
Todas as transições tomam `FOR UPDATE` na linha (duas abas não corrompem o estado). O payload da tarefa é só `{"report_id": ...}`. O executor segue o contrato dos módulos anteriores: laudo ausente ou fora de `generating` -> `{"status": "skipped"}`; Drive ou IA com erro repetível e tentativas sobrando -> `RetryableJobError` (nada gravado, o laudo continua `generating`); erro permanente ou última tentativa -> grava `failed` + código e retorna. Códigos: `credential_missing`, `drive_not_connected`, `no_usable_files`, `pseudonymization_failed` e os `ai_*`/`drive_*` padronizados. Tentativas: 3, como as outras tarefas. O worker registra o executor sempre; sem o Drive configurado o laudo falha com `drive_not_connected`, em vez de ficar "gerando" sem executor.

**10. API REST em `/api/v1/reports` (profissional apenas, `CurrentProfessional`).**
- `POST ""` `{template_id, patient_id, file_ids[1..10], files_confirmed: true}` -> 202 `{report_id, job_id, status}`. Ordem das checagens: modelo (404/409) -> paciente (404) -> arquivos (404/422) -> credencial (409) -> cria, enfileira e confirma. `files_confirmed` ausente ou falso é 422.
- `GET ""` (filtros `status`, `patient_id`, paginação; sem conteúdo), `GET /{id}` (estrutura, valores, campos em branco, trilha de arquivos, código de falha), `PATCH /{id}` `{values: {field_id: texto}}` (422 para campo fixo, desconhecido ou valor inválido; 409 em `generating`/`failed`; editar `approved` volta a `draft` e zera `approved_at`), `POST /{id}/approve` (só `draft`), `POST /{id}/retry` (só `failed`, 202), `DELETE /{id}` (204, qualquer estado).
- Os candidatos à confirmação vêm da listagem de arquivos que já existe (`GET /integrations/google-drive/files?patient_id=`), sem rota nova. O 404 de laudo de outro dono é idêntico ao de inexistente e uma varredura de rotas exige o service de `reports` (que liga o dono ao banco) em todas.
- O motivo de exclusão de arquivo por falta de texto só é conhecido **depois** de baixar; por isso a confirmação mostra nome, tamanho e data, e o laudo mostra, depois da geração, os arquivos usados e os não usados com o motivo.

**11. Logs.** Logger `saudia.reports`, `event=<nome> report=<id> status=<estado> code=<código|->`. Nunca texto, valor de campo, nome de paciente ou de arquivo, prompt ou resposta. `shared/pseudonymization` não loga nada.

**12. Testes.** Unitários da pseudonimização em tabela (nome com acento e caixa, nome parcial, número isolado, datas em cada formato, genéricos, restauração, código desconhecido, falha fechada). Integração do executor com o provedor de IA e o Google simulados por `httpx.MockTransport`, **inspecionando o pedido recebido** (nenhum nome, número, nascimento, anexo ou nome de arquivo). RLS direta, isolamento por HTTP, varredura de rotas, log com valores reconhecíveis, cifragem lida direto da coluna e um fluxo ponta a ponta (confirmar -> worker -> editar -> aprovar). Dados só fictícios, em PDFs gerados em teste (`tests/support/pdfs`, estendido com um gerador de PDF com texto e outro só com imagem).

## Risks / Trade-offs

- [Identificador de terceiro em texto livre vai à IA] -> risco residual aceito e escrito na proposta; revisão do advogado de LGPD; camada de NER como evolução; o profissional escolhe os arquivos e a chave de IA é dele.
- [Troca em excesso estraga o texto (nome comum igual a palavra)] -> aceito: o código não perde informação para a IA; só vale para partes de nome com 3 ou mais letras fora das partículas.
- [A IA inventa um valor] -> instrução de devolver `null`, campo em branco sinalizado, nada exportável sem aprovação humana.
- [Injeção de prompt dentro de um PDF] -> documentos tratados como dado, saída restrita a chaves conhecidas e texto simples, revisão humana, sem ferramentas.
- [Texto extraído de PDF com colunas ou tabelas sai fora de ordem] -> aceito no MVP; a IA lida com ordem imperfeita; melhoria futura.
- [Falha do Google no meio repete os downloads] -> aceito (no máximo 10 arquivos e 3 tentativas); nada fica gravado entre tentativas.
- [Em modo de teste o Google expira o token em 7 dias] -> o laudo falha com `drive_not_connected` e o profissional reconecta; verificação do app é pendência operacional.
- [Cifrar impede buscar dentro do laudo] -> sem necessidade hoje; a listagem usa as colunas em claro.

## Migration Plan

Migração 0007 aditiva (cria `reports`, índices, RLS e política). Rollback: `alembic downgrade 0006` (derruba a tabela e a política). Sem backfill. O worker precisa ser reiniciado para registrar `report.generate`.

## Open Questions

- Há tipos de arquivo além de PDF (Word, imagem) que a clínica use? Se sim, entram em fase própria, com a mesma regra de só texto.
- Vale guardar o modelo e o consumo de tokens da IA por laudo para custo e auditoria? Pode entrar depois sem mudar as specs.
