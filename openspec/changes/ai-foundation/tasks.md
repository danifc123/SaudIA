# Tasks

## 1. Base de provedores de IA (`shared/ai`)

- [x] 1.1 Mover `httpx` para as dependências de runtime em `pyproject.toml` e verificar que `pip install -e .` e `make lint` passam
- [x] 1.2 Teste falho, depois `AIRequest`, `AIResponse`, `AIProvider` e os erros padronizados (com `retryable`); verificar com testes unitários dos tipos e das mensagens sem chave nem conteúdo
- [x] 1.3 Teste falho, depois provedor falso determinístico; verificar que não faz requisição de rede
- [x] 1.4 Teste falho, depois registro/fábrica por nome (recusa nome desconhecido, `fake` recusado em produção); verificar com testes unitários e de configuração
- [x] 1.5 Conferir a documentação atual da API da Anthropic (Context7), teste de contrato com `httpx.MockTransport`, depois adaptador Claude (texto, PDF/imagem, JSON, tradução de erros); verificar que os testes passam
- [x] 1.6 Mesma sequência para o adaptador OpenAI e o compatível com OpenAI (endereço base próprio, sem seguir redirecionamento); verificar que os testes de contrato passam
- [x] 1.7 Mesma sequência para o adaptador Gemini; verificar que os testes de contrato passam
- [x] 1.8 Teste de log: chamadas com sucesso e falha não gravam chave, prompt, anexo nem resposta; verificar com o teste passando

## 2. Credencial de IA do profissional (`identity`)

- [x] 2.1 Teste falho, depois migração 0004 parte 1: tabela `ai_credentials` com RLS `ENABLE`+`FORCE`, política por dono e índice único em `owner_id`; verificar com `alembic upgrade head`/`downgrade` e testes de migração
- [x] 2.2 Testes de integração do isolamento por RLS (leitura, inserção e alteração em nome de outro dono recusadas), antes do repository; verificar que falham sem a política e passam com ela
- [x] 2.3 Modelo, repository (filtro por dono) e service com chave cifrada e `key_suffix`; verificar com testes unitários e de integração, incluindo a chave cifrada no banco
- [x] 2.4 Schemas validando provedor e `base_url` (esquema, hosts permitidos) e roteador `PUT/GET/DELETE /api/v1/ai-credential`, admin 403; verificar com testes HTTP (chave nunca na resposta)
- [x] 2.5 `POST /api/v1/ai-credential/test` com a chamada mínima via provedor (HTTP simulado): sucesso, chave recusada e sem credencial (404); verificar com testes HTTP
- [x] 2.6 `AICredentialService(...).provider()` (service já ligado ao dono) como service público e dependência do FastAPI; verificar que outro módulo obtém o provedor sem a chave e que a ausência levanta o erro claro
- [x] 2.7 Teste de log da credencial (cadastro, uso, falha e remoção sem chave) e varredura de rotas para exigir autenticação; verificar com os testes passando

## 3. Fila de tarefas e worker (`shared/jobs`)

- [x] 3.1 Teste falho, depois migração 0004 parte 2: tabela `jobs`, RLS por dono e função `claim_next_job()` `SECURITY DEFINER`; verificar com migração up/down e teste de que a função não devolve payload
- [x] 3.2 Testes de integração do isolamento de `jobs` por RLS, depois repository e enfileiramento (`enqueue`); verificar que o enfileiramento retorna sem executar
- [x] 3.3 Teste falho, depois reserva exclusiva com `SKIP LOCKED` e retomada por prazo de reserva vencido (relógio injetável); verificar com teste de dois workers concorrentes
- [x] 3.4 Registro de executores e laço de execução no contexto do dono (`bind_current_user`), conclusão, tipo sem executor e erros repetível/permanente com espera crescente e limite; verificar com testes de cada cenário
- [x] 3.5 `GET /api/v1/jobs/{id}` para o dono (404 para outro profissional, 403 para admin); verificar com testes HTTP
- [x] 3.6 Teste de log da fila (payload e resultado reconhecíveis nunca aparecem); verificar com o teste passando
- [x] 3.7 `app/worker.py` com polling configurável e encerramento limpo, serviço `worker` no `docker-compose.yml` e comando no `Makefile` se fizer sentido; verificar enfileirando um `noop` em ambiente local e vendo-o concluído

## 4. Integração e fechamento

- [x] 4.1 Rodar `make lint` e `make test` completos e verificar saída 0, mypy estrito e sem teste quebrado
- [x] 4.2 Anotar em `NOTAS-ATUALIZACAO-README.md` o que a Fase 3a muda (credencial de IA, provedores, worker) e verificar que o arquivo continua fora do commit
