# Proposal

## Why

O SaudIA hoje tem apenas planejamento (AGENTS.md e OpenSpec), sem nenhum código. Todas as fases seguintes (identity, patients + RLS, shared/ai + templates, integrations + reports) dependem de uma base executável e verificável: ambiente reproduzível, esqueleto do backend e do frontend, e uma esteira de qualidade (lint, tipagem, testes) que impeça regressões desde o primeiro commit. Fazer isso agora, antes de qualquer regra de negócio, evita retrabalho e garante que TDD, Ruff, mypy e CI já estejam valendo quando o código clínico chegar.

## What Changes

- Ambiente local com `docker-compose.yml` (PostgreSQL + backend) e `Makefile` com os alvos `test`, `lint` e `migrate`.
- Esqueleto do backend FastAPI: `main.py`, `config.py`, `database.py`, com endpoint `GET /health` coberto por teste.
- Alembic configurado (sem migrações de negócio), Ruff, mypy e pytest configurados no `pyproject.toml`.
- Estrutura de testes do backend (`tests/unit`, `tests/integration`) com um teste de integração contra PostgreSQL real em container.
- Esqueleto do frontend em `frontend/` com React + TypeScript + Vite, ESLint e Vitest, e um teste de componente inicial.
- Pipeline de CI no GitHub Actions: lint, tipagem e testes do backend e do frontend a cada push.
- `.env.example` com as variáveis necessárias, sem segredos.

### Fora de escopo

- Qualquer regra de negócio: login, JWT, 2FA, pacientes, RLS, templates, laudos, Drive, IA (fases seguintes, cada uma como mudança própria).
- Pastas dos módulos (`identity`, `patients` etc.): serão criadas só quando cada módulo for implementado.
- Fila de tarefas e worker, `shared/ai`, criptografia e auditoria.
- Playwright (E2E): entra quando existir um fluxo crítico para cobrir.
- Varredura de dependências e de segredos no CI: tratada em mudança própria de segurança, antes de dados reais.
- Deploy, VPS, criação do repositório no GitHub e push.

## Capabilities

### New Capabilities

- `backend-api-foundation`: aplicação FastAPI com configuração por variáveis de ambiente, acesso ao PostgreSQL, migrações Alembic e endpoint de saúde.
- `dev-environment`: execução local reproduzível via Docker Compose e comandos padronizados do Makefile.
- `quality-pipeline`: lint, tipagem e testes automatizados localmente e no CI do GitHub Actions.
- `frontend-foundation`: aplicação React + TypeScript + Vite com lint e testes unitários.

### Modified Capabilities

Nenhuma (não existem specs anteriores).

## Impact

- **Módulos afetados:** nenhum módulo de negócio (compliance, identity, integrations, organizations, patients, reports, templates). A mudança cria apenas a base em `backend/app/` (main, config, database) e `frontend/`.
- **Impacto LGPD/privacidade:** nenhum dado de paciente é criado ou tratado. Pontos de cuidado já estabelecidos aqui: segredos apenas por variáveis de ambiente (`.env` ignorado pelo Git, `.env.example` sem valores reais), logs sem conteúdo sensível e testes usando somente dados fictícios.
- **Código novo:** `backend/`, `frontend/`, `docker-compose.yml`, `Makefile`, `.github/workflows/`, `.env.example`.
- **Dependências novas:** Python (FastAPI, SQLAlchemy, Alembic, pytest, Ruff, mypy), Node (React, Vite, TypeScript, ESLint, Vitest), imagem Docker do PostgreSQL.
- **APIs:** apenas `GET /health`, sem dados sensíveis.
