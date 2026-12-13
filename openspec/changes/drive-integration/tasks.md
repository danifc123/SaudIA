# Tasks

## 1. Configuração e extensão de `patients`

- [ ] 1.1 Teste falho, depois `Settings` com `google_client_id`, `google_client_secret`, `google_redirect_uri` (opcionais), `frontend_url` e `google_drive_configured`; atualizar `.env.example` sem valores reais; verificar com testes unitários (configurado e não configurado)
- [ ] 1.2 Testes de integração falhos, depois `PatientService.find_active_by_identity(name, number)` (nome sem diferenciar maiúsculas, número exato, só ativos, só do dono, devolve lista); verificar com os cenários de uma, nenhuma e várias correspondências, arquivado e paciente de outro dono

## 2. Leitura do nome do arquivo

- [ ] 2.1 Testes unitários falhos, depois `parse_file_name` pura: com e sem número, divisão no último " - ", sufixo não numérico fica no nome, extensão `.pdf` em qualquer caixa, nome vazio e sem extensão são inválidos; verificar cada exemplo da spec

## 3. Persistência e isolamento

- [ ] 3.1 Teste de migração falho, depois migração 0006 (`drive_connections` e `drive_files`, CHECKs, único por dono em ambas, FK `SET NULL` para `patients`, RLS `ENABLE`+`FORCE` e política por dono); verificar com `upgrade`/`downgrade` e teste de modelos equivalentes ao esquema
- [ ] 3.2 Testes de integração do isolamento por RLS (leitura sem filtro, inserção em nome de outro dono, alteração e exclusão ignoradas) para as duas tabelas, antes dos repositories; verificar que falham sem a política e passam com ela
- [ ] 3.3 Modelos e repositories filtrando por dono (conexão: get, get para alterar com trava, save, delete; arquivos: upsert por `drive_file_id`, list com filtros e paginação, get, remover os que sumiram, apagar todos do dono); verificar com testes de integração, incluindo a exclusão de paciente zerando `patient_id`

## 4. Cliente do Google

- [ ] 4.1 Testes falhos com `MockTransport`, depois `exchange_code`, `refresh_access_token` e `revoke`; verificar o formato dos pedidos, que o token nunca aparece em mensagem de erro e o mapeamento de `invalid_grant`/401 para `drive_authorization_revoked`
- [ ] 4.2 Testes falhos, depois `get_folder`, `list_folders` e `list_pdfs` (consulta restrita à pasta e a PDF, `fields` mínimos, paginação por `pageToken`, nenhuma chamada com `alt=media`); verificar com respostas simuladas em várias páginas
- [ ] 4.3 Testes falhos, depois o mapeamento de erros (404 e 403 de permissão para `drive_folder_not_found`, 429 e 403 de limite para `drive_rate_limit`, 5xx e timeout para `drive_unavailable`) com `code` e `retryable`; verificar que o corpo do Google não vira mensagem

## 5. Conexão e pasta (service)

- [ ] 5.1 Testes falhos, depois `DriveConnectionService.start_authorization`: estado JWT assinado (propósito, validade de 10 min, `jti`), hash do `jti` gravado em conexão `pending`, URL com escopo `drive.readonly`, `access_type=offline` e `prompt=consent`; verificar que nenhum token é gravado
- [ ] 5.2 Testes falhos, depois `complete_authorization` (estado válido conecta e cifra o token; adulterado, expirado, de outro propósito e reutilizado são recusados; reconectar mantém a pasta); verificar o token cifrado no banco e fora das respostas
- [ ] 5.3 Testes falhos, depois estado, listagem de pastas, escolha da pasta (422 se não for pasta acessível, 409 sem conexão) e desconexão (revoga, mesmo com falha na revogação; apaga conexão e índice); verificar com testes de integração
- [ ] 5.4 Testes falhos, depois `request_sync` (409 sem conexão, sem pasta ou com tarefa pendente/em andamento; trava a linha; enfileira `drive.sync` com payload vazio); verificar com testes de integração, incluindo o SQL com `FOR UPDATE`

## 6. Arquivos e associação (service)

- [ ] 6.1 Testes falhos, depois `apply_listing` (upsert, associação automática pelas regras da spec, motivos `invalid_name`, `patient_not_found` e `ambiguous`, remoção dos que sumiram, preservação do que é manual); verificar cada cenário de `drive-file-association`
- [ ] 6.2 Testes falhos, depois associação manual e desfazer (paciente de outro dono responde como inexistente, desfazer impede a reassociação automática, arquivo de outro dono responde 404) e a listagem com filtros e motivo; verificar com testes de integração

## 7. Sincronização em segundo plano

- [ ] 7.1 Testes falhos, depois o executor `drive.sync`: sucesso grava índice e `last_sync_*`, erro repetível levanta `RetryableJobError` sem gravar, erro permanente e última tentativa gravam o código e retornam, conexão ausente retorna `skipped`; verificar com Google simulado e a RLS do dono
- [ ] 7.2 Testes falhos, depois os códigos `drive_authorization_revoked` (conexão vira `needs_reconnect`), `drive_folder_not_found` e `drive_folder_too_large` (índice anterior mantido); verificar cada cenário da spec
- [ ] 7.3 Registrar o executor em `app/worker.py` (com as variáveis do Google e a chave) e testar o registro; verificar com o teste do worker
- [ ] 7.4 Teste de log falho, depois o logger `saudia.integrations` só com ids, estados e códigos; verificar com nomes de arquivo, nomes de paciente e token reconhecíveis em sucesso e falha

## 8. API REST

- [ ] 8.1 Testes falhos, depois `POST /authorization`, `GET /callback` (redireciona 303 com `drive=connected|error`, sem detalhes) e 503 sem configuração; verificar com testes HTTP, inclusive o admin recebendo 403 e o retorno sem cabeçalho de autorização
- [ ] 8.2 Testes falhos, depois `GET ""`, `DELETE ""`, `GET /folders`, `PUT /folder` e `POST /sync` (202, 409 nos casos da spec); verificar que nenhuma resposta traz token
- [ ] 8.3 Testes falhos, depois `GET /files` (filtros e paginação), `PUT` e `DELETE /files/{id}/patient`; verificar o motivo nos não identificados
- [ ] 8.4 Testes de isolamento HTTP (404 idêntico ao inexistente em todas as rotas por id, listagem isolada, 403 admin) e varredura de rotas exigindo o service ligado ao banco em todas menos o `callback`; verificar com os testes passando

## 9. Fechamento

- [ ] 9.1 Teste ponta a ponta com Google simulado: conectar, escolher a pasta, sincronizar com nomes variados (associado, ambíguo, fora do padrão, paciente novo criado depois), associar manualmente, sincronizar de novo mantendo a decisão manual, desconectar e ver tudo apagado; mais o caminho de falha
- [ ] 9.2 Rodar `make lint`, `make test` e `.claude/skills/revisar-spec/scripts/check_rules.py --base <commit da proposta>^` e verificar saída 0 e sem achados novos
- [ ] 9.3 Anotar em `NOTAS-ATUALIZACAO-README.md` o que a Fase 4 muda (incluindo as variáveis do Google e o que configurar no Google Cloud) e verificar que o arquivo continua fora do commit
