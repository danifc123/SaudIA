# Design

## Context

Projeto greenfield: só existem AGENTS.md, OpenSpec e documentação. A motivação e o escopo estão em `proposal.md`; os requisitos, nas specs da mudança. O ambiente de desenvolvimento do Daniel é Windows 11 com Python 3.13, Node 24 e Docker Desktop 27. Na verificação desta proposta, o `make` não estava instalado e o daemon do Docker não estava em execução (detalhes em Riscos).

A estrutura segue o AGENTS.md: monólito modular em `backend/app/` com `main.py`, `config.py`, `database.py` e `dependencies.py`, e frontend em `frontend/src/features/`. Pastas de módulos de negócio não são criadas aqui.

## Goals / Non-Goals

**Goals:**
- Um comando sobe o ambiente (`docker compose up`) e três comandos cobrem o dia a dia (`make test`, `make lint`, `make migrate`).
- Os mesmos comandos de qualidade rodam localmente e no CI, para não haver divergência.
- Deixar pronto o ponto de extensão para as próximas fases (sessão de banco injetável, Alembic configurado, `tests/` por tipo) sem antecipar regra de negócio.

**Non-Goals:**
- Não decidir autenticação, RLS, fila ou camada de IA.
- Não otimizar imagens Docker para produção nem definir deploy.
- Não adotar monorepo tooling (Nx, Turborepo etc.): são dois projetos independentes.

## Decisions

1. **Gerenciamento de dependências do backend: `pyproject.toml` com extras `dev`, instalado por `pip`.**
   Um único arquivo concentra dependências, Ruff, mypy e pytest. Alternativa: `uv` ou Poetry, mais rápidos, mas adicionam uma ferramenta global e um lockfile próprio. Pode ser migrado depois sem mudar specs.

2. **SQLAlchemy 2.0 síncrono com psycopg 3.**
   O volume do produto é de poucos profissionais, e rotas síncronas do FastAPI rodam em threadpool. Sessão síncrona simplifica o `SET LOCAL` do RLS na fase de patients e os testes. Alternativa: async (asyncpg), com mais complexidade e sem ganho no MVP. A tarefa pesada vai para a fila, não para a requisição.

3. **Configuração com `pydantic-settings`.**
   Valida variáveis de ambiente na subida e falha cedo nomeando a variável ausente, sem imprimir valores (spec `backend-api-foundation`). Alternativa: `os.environ` manual, sem validação tipada.

4. **`GET /health` sem acesso ao banco; rota separada de prontidão só quando necessária.**
   O `/health` informa que o processo está vivo e é usado pelo healthcheck. A conexão com o banco é validada nos testes de integração e na dependência de sessão (erro 503 sem expor a URL). Isso evita que uma queda do banco derrube o healthcheck do contêiner e reinicie o backend à toa.

5. **Testes de integração usam um PostgreSQL real indicado por `TEST_DATABASE_URL`.**
   Localmente é o serviço `db` do Compose, publicado na porta **5433** do host (a 5432 costuma estar ocupada por outro PostgreSQL no Windows); no CI, um service container do GitHub Actions. Alternativa: testcontainers, que cria um banco por execução, mas exige acesso ao socket do Docker (frágil no Windows) e é mais lento. O isolamento por teste vem de transação com rollback, e RLS é tratado na fase de patients.

6. **Compose com healthcheck no PostgreSQL e `depends_on: condition: service_healthy` no backend.**
   Atende o requisito de aguardar o banco. Volume nomeado preserva os dados locais. O `.env` alimenta ambos os serviços.

7. **Makefile como fachada fina.**
   Cada alvo chama os comandos reais (`pytest`, `ruff`, `mypy`, `alembic`, `npm`) e o CI chama os mesmos comandos, não o Make, para não exigir `make` no runner. Alternativa: apenas scripts npm/pip, mas o AGENTS.md define o Makefile como interface.

8. **Frontend: Vite + React + TypeScript 6.0, ESLint (flat config), Vitest com Testing Library e jsdom, `npm`.**
   É o padrão atual do ecossistema. O template do Vite já vem com oxlint e TypeScript 7.0; trocamos para ESLint (exigido pelo AGENTS.md) e fixamos o TypeScript em `~6.0`, porque o `typescript-eslint` ainda não aceita o 7.0. Reavaliar quando houver suporte. Pastas em kebab-case dentro de `src/features/`, criadas sob demanda. Alternativa: Next.js, desnecessário (SPA atrás de API privada, sem SEO).

9. **CI em um workflow com dois jobs paralelos (backend e frontend).**
   O job do backend sobe um service container do PostgreSQL, instala `.[dev]`, roda Ruff, mypy, migrações e pytest. O do frontend roda ESLint, `tsc`, Vitest e build. Varredura de dependências e de segredos fica para mudança própria.

10. **Migração-base vazia (`0001_baseline`).**
    Sem nenhuma revisão, o Alembic não cria a tabela de versões e "banco na revisão mais recente" não seria verificável. A revisão-base não altera o esquema; as migrações de negócio entram nas fases seguintes.

11. **`make migrate` roda no contêiner do backend.**
    A `DATABASE_URL` do `.env` aponta para o host `db`, que só resolve dentro do Compose. O alvo usa `docker compose run --rm --build backend alembic upgrade head`, o que também exercita a imagem.

12. **Dados e logs: nada sensível.**
    O log de acesso padrão do uvicorn grava a query string, então fica desativado (`--no-access-log` no `CMD` do Dockerfile) e o logger próprio `saudia.access` registra só método, caminho, status e duração. Encontrado no verify e corrigido com testes.
    O backend usa o logging com metadados (método, rota, status). Fixtures usam nomes fictícios. Os testes cobrem a ausência de corpo de requisição nos logs, como pede o AGENTS.md.

## Risks / Trade-offs

- **Aviso de depreciação do `httpx` com o Starlette TestClient** → só um aviso; os testes passam. Reavaliar a dependência de teste quando o FastAPI/Starlette a atualizar.
- **`make` não instalado no Windows** → o Makefile é requisito do AGENTS.md. Mitigação: instalar o GNU Make (ex.: `winget install GnuWin32.Make` ou via Chocolatey) com confirmação do Daniel antes de usar; o CI não depende dele.
- **Daemon do Docker desligado na verificação** → testes de integração e `docker compose up` exigem o Docker Desktop em execução. Mitigação: iniciar o Docker Desktop antes da fase de integração; os testes unitários e o lint independem dele.
- **Fins de linha CRLF no Windows** → scripts e arquivos montados no contêiner podem quebrar. Mitigação: `.gitattributes` forçando LF em arquivos de código, `Makefile` e shell.
- **Versões fixadas cedo demais** → dependências envelhecem. Mitigação: faixas compatíveis no `pyproject.toml` e `package.json`, com lockfile do npm versionado.
- **Esqueleto pode induzir estrutura "por precaução"** → Mitigação: não criar pastas de módulos nem arquivos vazios; só o que os testes e specs desta mudança exigem.

## Migration Plan

Não há dados nem sistema anterior. Implantação = merge em `dev`. Rollback = reverter os commits; nenhuma migração de dados de negócio é criada (Alembic fica configurado e sem revisões de negócio).

## Open Questions

- Versão exata do PostgreSQL no Compose (sugestão: 17, a mais recente estável; a produção na VPS deve usar a mesma versão maior).
- Se o repositório do GitHub só for criado depois, o workflow de CI fica pronto, mas só roda quando houver o remoto.
