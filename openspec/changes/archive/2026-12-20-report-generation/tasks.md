# Tasks

## 1. Pseudonimização (`shared/pseudonymization`)

- [x] 1.1 Testes unitários falhos, depois a normalização para comparar (sem acento, sem diferenciar caixa, espaços repetidos colapsados) com o mapa de posições de volta ao texto original; verificar que o texto fora dos trechos trocados não muda
- [x] 1.2 Testes falhos em tabela, depois a troca do paciente: nome completo e partes com 3 ou mais letras (exceto partículas) por `[PACIENTE_1]`, número isolado por `[IDENTIFICADOR_1]`, nascimento em todos os formatos da design por `[NASCIMENTO_1]`; verificar nome com acento, em caixa alta e quebrado em espaços, e número dentro de outro número (não troca)
- [x] 1.3 Testes falhos, depois os genéricos: CPF, e-mail e telefone de terceiros por `[CPF_n]`, `[EMAIL_n]`, `[TELEFONE_n]`, numerados por valor distinto e com o mesmo código para o mesmo valor; verificar cada cenário da spec
- [x] 1.4 Testes falhos, depois `restore`: troca de volta só os códigos criados naquela instância (nome parcial vira o nome completo) e mantém código desconhecido; verificar com o ciclo apply/restore
- [x] 1.5 Testes falhos, depois `leaked` (falha fechada: nome completo ou número do paciente ainda presentes depois da troca); verificar o cenário do identificador que sobra
- [x] 1.6 Teste de log falho, depois confirmar que o componente não grava log com nome, CPF ou texto reconhecíveis, em sucesso e em falha; verificar com `caplog`

## 2. Extensões públicas em outros módulos

- [x] 2.1 Teste de integração falho, depois `TemplateService.confirmed_structure(id)` (nome e estrutura validada; 404 para modelo inexistente ou de outro dono; `InvalidStateError` se não estiver confirmado); verificar com modelo em cada estado
- [x] 2.2 Testes de integração falhos, depois `DriveFileService.files_of_patient(patient_id, file_ids)` (devolve id, nome e tamanho na ordem pedida; recusa arquivo de outro paciente, sem associação, inexistente ou de outro dono, com o mesmo erro de inexistente); verificar o isolamento
- [x] 2.3 Testes falhos com `MockTransport`, depois `GoogleDriveClient.download` (`alt=media` em fluxo, interrompe ao passar de `max_bytes` com `drive_file_too_large`, mapeia 401/403/404/429/5xx para os códigos existentes sem token nem corpo em mensagem); verificar cada mapeamento
- [x] 2.4 Testes de integração falhos, depois `DriveConnectionService.read_file(file_id, max_bytes)` (só arquivo do índice do dono, sem chamar o Google para outro dono, tamanho do índice acima do limite recusado antes de baixar, revogação marca "precisa reconectar", nada gravado); verificar com o log sem nome de arquivo, conteúdo ou token

## 3. Persistência e isolamento

- [x] 3.1 Teste de migração falho, depois a migração 0007 (`reports`, CHECK de estado, FK `patients` com CASCADE e `templates` com SET NULL, índices, RLS `ENABLE`+`FORCE` e política por dono); verificar com `upgrade`/`downgrade`
- [x] 3.2 Testes de integração do isolamento por RLS (leitura sem filtro, inserção em nome de outro dono, alteração e exclusão ignoradas) antes do repository; verificar que falham sem a política e passam com ela
- [x] 3.3 Modelo e repository filtrando por dono, com `content_encrypted` carregado só sob demanda e `FOR UPDATE` para transições; verificar que a coluna não mostra valor de campo, nome de arquivo ou texto do modelo em claro, que excluir o paciente remove os laudos e que excluir o modelo mantém o laudo

## 4. Extração de texto dos PDFs

- [x] 4.1 Estender `tests/support/pdfs` com um gerador de PDF com texto fictício e outro só com imagem (escaneado); verificar abrindo os dois com `pypdfium2`
- [x] 4.2 Testes falhos, depois a extração de texto em memória com as regras da design (`unreadable`, `too_many_pages`, `no_text` com menos de 50 caracteres úteis, espaços normalizados); verificar cada motivo de exclusão da spec
- [x] 4.3 Testes falhos, depois a montagem do corpus (ordem confirmada, cada arquivo inteiro ou `text_limit`, arquivo menor depois ainda pode caber, `too_large` pelo tamanho do índice, `no_usable_files` quando nada sobra); verificar o limite de 120 mil caracteres e que nenhum byte é guardado

## 5. Pedido e resposta da IA

- [x] 5.1 Testes falhos, depois o pedido (`response_format="json"`, sem anexos, campos variáveis com `id`, `label`, `data_type` e `instruction`, documentos como `DOCUMENTO n`, instrução de tratar o documento como dado); verificar que o pedido não traz nome de arquivo nem campo fixo
- [x] 5.2 Testes falhos, depois o tratamento da resposta (cerca de código, chaves desconhecidas descartadas, restauração antes da validação, `date` normalizada para `dd/mm/aaaa`, `number`, texto acima do limite em branco, resposta que não é objeto como `AIInvalidResponseError`); verificar cada cenário de validação da spec

## 6. Criação e tarefa de geração

- [x] 6.1 Testes de integração falhos, depois `ReportService.create` (ordem das checagens: modelo, paciente, arquivos, credencial; `files_confirmed` obrigatório; cria cifrado, enfileira `report.generate` só com o id e confirma a transação); verificar com um teste de persistência com sessão real fechada e relida
- [x] 6.2 Testes falhos, depois o executor no caminho feliz (baixa, extrai, pseudonimiza, chama a IA simulada, restaura, valida, grava `draft` com a trilha dos arquivos); verificar **inspecionando o pedido recebido pelo provedor**: nenhum nome, número, nascimento, anexo ou nome de arquivo
- [x] 6.3 Testes falhos, depois os erros: repetível com tentativas sobrando levanta `RetryableJobError` sem gravar, permanente e última tentativa gravam `failed` com o código, `credential_missing`, `drive_not_connected`, `no_usable_files`, `pseudonymization_failed` (nada enviado ao provedor), laudo ausente ou fora de `generating` retorna `skipped`; verificar cada código da spec
- [x] 6.4 Registrar o executor em `app/worker.py` (sempre; sem o Drive configurado a geração falha com `drive_not_connected`) e testar o registro; verificar com o teste do worker
- [x] 6.5 Teste de log falho, depois o logger `saudia.reports` só com ids, estados e códigos; verificar com nomes, textos e valores reconhecíveis em sucesso e em falha

## 7. Revisão do rascunho

- [x] 7.1 Testes de integração falhos, depois a listagem (filtros `status` e `patient_id`, paginação, sem conteúdo) e a consulta (estrutura, valores, campos em branco, trilha de arquivos, código de falha); verificar a consulta de um rascunho
- [x] 7.2 Testes falhos, depois a edição dos campos variáveis (valida pelo tipo, recusa campo fixo ou desconhecido, 409 em `generating`/`failed`, editar `approved` volta a `draft` e zera `approved_at`); verificar cada cenário da spec
- [x] 7.3 Testes falhos, depois aprovar (só `draft`), repetir (só `failed`, nova tarefa, volta a `generating`) e excluir (qualquer estado); verificar as transições inválidas com 409 e o log sem valores de campos

## 8. API REST e isolamento

- [x] 8.1 Testes HTTP falhos, depois os schemas e as rotas `POST ""` (202; 422 sem confirmação, lista vazia ou com mais de 10; 404/409 das checagens), `GET`, `PATCH`, `approve`, `retry` e `DELETE`, com `CurrentProfessional`; verificar que nenhuma resposta traz conteúdo cifrado ou chave
- [x] 8.2 Testes de isolamento HTTP (404 idêntico ao inexistente em todas as rotas por id, listagem isolada, 403 do admin) e varredura de rotas exigindo o service de `reports` em todas; verificar com os testes passando
- [x] 8.3 Incluir o router em `app/main.py` e rodar a suíte completa; verificar que nada anterior quebrou

## 9. Fechamento

- [x] 9.1 Teste ponta a ponta com Google e IA simuladas: conectar, associar arquivos, criar o laudo (um arquivo com texto, um escaneado e um com o nome do paciente no corpo), worker gerando, conferir o pedido recebido pela IA, editar um campo, aprovar, editar de novo (volta a rascunho), excluir; mais o caminho de falha
- [x] 9.2 Rodar `make lint`, `make test` e `.claude/skills/revisar-spec/scripts/check_rules.py --base <commit da proposta>^` e verificar saída 0 e sem achados novos
- [x] 9.3 Anotar em `NOTAS-ATUALIZACAO-README.md` o que a Fase 5 (geração) muda, incluindo a política de só texto, os limites e o risco residual da pseudonimização, e verificar que o arquivo continua fora do commit
