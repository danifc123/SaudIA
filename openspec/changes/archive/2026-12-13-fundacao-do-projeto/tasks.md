# Tasks

Convenção: em cada tarefa de código, escrever primeiro o teste que falha (Red), implementar o mínimo (Green) e refatorar. Testes no padrão AAA, com nomes explícitos e somente dados fictícios.

## 1. Base do repositório e backend (tooling)

- [x] 1.1 Criar `.gitattributes` (LF para código, `Makefile` e shell) e `.env.example` com `DATABASE_URL`, `TEST_DATABASE_URL` e variáveis do PostgreSQL com valores de exemplo; verificar que `.env` é ignorado (`git check-ignore .env`) e que `.env.example` não tem segredo real
- [x] 1.2 Criar `backend/pyproject.toml` (FastAPI, SQLAlchemy 2, psycopg 3, Alembic, pydantic-settings; extras `dev` com pytest, httpx, Ruff, mypy) com configuração de Ruff, mypy (strict) e pytest; verificar com `pip install -e "backend[dev]"` e `ruff --version`, `mypy --version`, `pytest --version`
- [x] 1.3 Criar `backend/tests/unit/` e `backend/tests/integration/` com `conftest.py` mínimo; verificar que `pytest` roda e coleta zero testes sem erro

## 2. Configuração da aplicação (spec: backend-api-foundation)

- [x] 2.1 Escrever teste `deveria_falhar_na_inicializacao_quando_database_url_estiver_ausente`, ver falhar, implementar `app/config.py` com `pydantic-settings`; verificar que o teste passa e que a mensagem nomeia a variável sem expor outros valores
- [x] 2.2 Escrever teste `deveria_carregar_configuracao_quando_variaveis_obrigatorias_estiverem_definidas`, ver falhar e fazer passar; verificar com `pytest backend/tests/unit`

## 3. Endpoint de saúde (spec: backend-api-foundation)

- [x] 3.1 Escrever teste `deveria_responder_200_com_status_ok_quando_aplicacao_estiver_no_ar`, ver falhar, implementar `app/main.py` com `GET /health`; verificar que o teste passa
- [x] 3.2 Escrever teste `deveria_retornar_apenas_status_no_corpo_do_health` (sem URL, credenciais ou versões), ver falhar se necessário e ajustar; verificar que o teste passa
- [x] 3.3 Escrever teste `deveria_registrar_somente_metadados_no_log_quando_requisicao_tiver_corpo` (usa texto fictício, valida por `caplog`), implementar o log de acesso sem corpo; verificar que o teste passa

## 4. Banco e migrações (spec: backend-api-foundation)

- [x] 4.1 Escrever teste de integração `deveria_abrir_e_fechar_sessao_por_requisicao` contra o PostgreSQL de teste, ver falhar, implementar `app/database.py` e a dependência de sessão em `app/dependencies.py`; verificar que o teste passa com o banco em execução
- [x] 4.2 Escrever teste unitário `deveria_responder_503_sem_expor_credenciais_quando_banco_estiver_indisponivel`, ver falhar, tratar a indisponibilidade na dependência de sessão; verificar que o teste passa
- [x] 4.3 Configurar Alembic em `backend/` (lendo `DATABASE_URL` do ambiente, sem revisões de negócio); escrever teste de integração `deveria_aplicar_migracoes_em_banco_vazio_e_ser_idempotente` e verificar que passa em execução repetida

## 5. Ambiente local (spec: dev-environment)

- [x] 5.1 Criar `backend/Dockerfile` (Python 3.13) e `docker-compose.yml` com PostgreSQL 17 (volume nomeado e healthcheck) e backend (`depends_on` com `service_healthy`, usando o `.env`); verificar com `docker compose config` sem erros
- [x] 5.2 Confirmar com o Daniel e instalar o GNU Make no Windows (ou definir alternativa); verificar com `make --version`
- [x] 5.3 Criar `Makefile` com `test`, `lint` e `migrate` chamando os comandos reais do backend e do frontend; verificar que cada alvo retorna código diferente de zero quando o comando falha (ex.: violação proposital de Ruff, revertida em seguida)
- [x] 5.4 Iniciar o Docker Desktop, rodar `docker compose up` a partir de um `.env` copiado de `.env.example` e verificar que `GET /health` responde 200; rodar `make migrate` e reiniciar os contêineres para confirmar a persistência do volume com dado fictício

## 6. Frontend (spec: frontend-foundation)

- [x] 6.1 Criar o projeto em `frontend/` com Vite + React + TypeScript, ESLint (flat config) e Vitest + Testing Library + jsdom, com `lang="pt-BR"` no `index.html`; verificar com `npm run build` e `npm run lint`
- [x] 6.2 Escrever teste `deveria_exibir_o_titulo_do_sistema_quando_a_pagina_inicial_for_renderizada`, ver falhar, implementar o componente inicial; verificar com `npm test`
- [x] 6.3 Escrever teste `deveria_declarar_idioma_pt_br_no_documento_html`, ver falhar se necessário e ajustar; verificar que passa
- [x] 6.4 Criar `src/features/` somente se um arquivo da mudança o exigir; verificar que nenhuma pasta vazia ou "por precaução" foi criada (`git status`)
- [x] 6.5 Verificar que o build (`dist/`) não contém segredos, buscando padrões de chave de API e valores do `.env`

## 7. CI (spec: quality-pipeline)

- [x] 7.1 Criar `.github/workflows/ci.yml` com o job do backend (service container PostgreSQL, Ruff, mypy, migrações, pytest) e o job do frontend (ESLint, `tsc`, Vitest, build), acionado em push e pull request; verificar a sintaxe do YAML localmente (por exemplo, com `actionlint`, se disponível, ou revisão do arquivo)
- [x] 7.2 Garantir que os testes unitários rodam sem banco (`pytest backend/tests/unit` com o PostgreSQL parado) e que os de integração usam `TEST_DATABASE_URL`; verificar executando os dois conjuntos separadamente
- [x] 7.3 Registrar no `README.md` e em `AGENTS.md` (se necessário) apenas o que mudou de fato nos comandos, e verificar que o README não afirma o que ainda não funciona

## 8. Verificação final

- [x] 8.1 Rodar `make lint` e `make test` completos e registrar os resultados reais, incluindo falhas
- [x] 8.2 Rodar `openspec validate fundacao-do-projeto --strict` e verificar que passa

## Workflow follow-up

- Mostrar o diff ao Daniel e commitar em `dev` com Conventional Commits em inglês, um commit por grupo lógico.
- Executar o verify da mudança e arquivá-la com o archive depois da aprovação.
- A primeira execução real do CI depende da criação do repositório no GitHub e do push (ações que exigem confirmação).
