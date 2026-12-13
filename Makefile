# Interface padronizada de comandos do SaudIA (AGENTS.md, seção 9).
# Requer: Docker em execução, backend/.venv criado e dependências do frontend instaladas.

ifeq ($(OS),Windows_NT)
  VENV_BIN := .venv/Scripts
else
  VENV_BIN := .venv/bin
endif

# Variáveis do .env (TEST_DATABASE_URL etc.) ficam disponíveis para os comandos.
-include .env
export

.PHONY: db-up lint migrate test

# Sobe o PostgreSQL local e espera ele ficar saudável.
db-up:
	docker compose up -d --wait db

# Roda os linters e a checagem de tipos do backend e do frontend.
lint:
	cd backend && $(VENV_BIN)/ruff check . && $(VENV_BIN)/ruff format --check . && $(VENV_BIN)/mypy
	cd frontend && npm run lint

# Aplica as migrações pendentes no banco do Compose.
migrate: db-up
	docker compose run --rm --build backend alembic upgrade head

# Roda todos os testes (unitários e de integração do backend, e do frontend).
test: db-up
	cd backend && $(VENV_BIN)/pytest
	cd frontend && npm test
