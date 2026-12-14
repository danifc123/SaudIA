# Guia de contribuição

O SaudIA é um projeto **privado**. Este guia resume como trabalhar nele; as regras completas e a fonte única de verdade continuam em [`AGENTS.md`](AGENTS.md). Se este guia e o `AGENTS.md` divergirem, vale o `AGENTS.md`, e a divergência deve ser avisada.

## Antes de começar

1. Leia o [`AGENTS.md`](AGENTS.md), principalmente as seções 3 (arquitetura), 4 (privacidade) e 11 (o que não fazer).
2. Leia [`docs/arquitetura.md`](docs/arquitetura.md) e [`docs/seguranca-e-privacidade.md`](docs/seguranca-e-privacidade.md).
3. Prepare o ambiente: [`README.md`](README.md) e [`docs/configuracao.md`](docs/configuracao.md).

## Ambiente

Pré-requisitos (README e CI): Docker e Docker Compose, Git, `make`, Python 3.13 (`requires-python >= 3.13`) e Node 24 (versão usada no CI).

```powershell
Copy-Item .env.example .env
docker compose up
```

Para lint e testes fora do contêiner, crie o ambiente virtual do backend e instale o frontend (comandos do README; verificados em 2026-12-14 com Python 3.13.14 e Node 24.18.0):

```powershell
cd backend
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"
cd ../frontend
npm install
```

## Comandos

O `Makefile` é a interface padronizada:

| Comando | O que faz |
|---|---|
| `make test` | Sobe o PostgreSQL do Compose e roda `pytest` (backend) e `npm test` (frontend, Vitest) |
| `make lint` | Backend: `ruff check`, `ruff format --check` e `mypy`. Frontend: `npm run lint` (ESLint e `tsc`) |
| `make migrate` | Aplica as migrations pendentes (`alembic upgrade head`) no banco do Compose |
| `make db-up` | Sobe só o PostgreSQL e espera ficar saudável |

Os testes de integração exigem `TEST_DATABASE_URL` (veja `.env.example`). O CI (`.github/workflows/ci.yml`) roda os mesmos passos em push e em pull request.

**Estado verificado em 2026-12-14** (rodando os comandos do `Makefile` diretamente, sem o `make`): `ruff check`, `ruff format --check`, `mypy`, `npm run lint` e `npm test` passaram, e o `pytest` do backend passou com 530 testes (unitários e de integração). O alvo `make` em si, `make migrate` e o workflow de CI não foram executados.

<a id="testes-de-integracao-e-conflito-de-porta"></a>

### Testes de integração e conflito de porta

O Compose publica o PostgreSQL na porta `5433` do host. Se outro PostgreSQL já escuta nela (por exemplo, um nativo do Windows), os testes conectam no banco errado e falham com `password authentication failed`, sem relação com o código. Para checar quem escuta a porta, no PowerShell:

```powershell
Get-NetTCPConnection -LocalPort 5433 -State Listen
```

Contorno usado na verificação: subir um PostgreSQL 17 de teste em outra porta, com as mesmas credenciais do `.env`, e apontar `TEST_DATABASE_URL` para essa porta ao rodar o `pytest`. [PERGUNTA: quer que a porta do host seja configurável no `docker-compose.yml` (por exemplo, por variável de ambiente)? Hoje ela é fixa em `5433`.]

## Fluxo de trabalho

O projeto é spec-driven com **OpenSpec** (`openspec/`):

1. **Spec primeiro.** Feature nova ou mudança de comportamento começa numa change do OpenSpec (`proposal`, specs com cenários Given/When/Then, `design`, `tasks`). As changes concluídas ficam em `openspec/changes/archive/`; as specs vigentes, em `openspec/specs/`.
2. **TDD.** Escreva o teste que falha, implemente o mínimo, refatore. Não avance com testes quebrando. Todo bug corrigido ganha teste de regressão **antes** do fix.
3. **Revise a spec aplicada.** Ao terminar de aplicar uma spec, rode `/revisar-spec` (script mecânico mais agente revisor sobre o diff) antes do verify. Ele só sugere; as correções dependem de aprovação (`AGENTS.md`, seção 7).
4. **Atualize a documentação** que a mudança afetou, na mesma mudança.

### Testes

- Padrão **AAA** (Arrange, Act, Assert), com as seções separadas visualmente.
- Nomes explícitos, mesmo longos. Ex.: `deveria_recusar_leitura_quando_paciente_pertence_a_outro_profissional`.
- Unitários com `pytest` (`backend/tests/unit/`) e Vitest (frontend); integração com PostgreSQL real (`backend/tests/integration/`); E2E com Playwright está previsto no `AGENTS.md`, mas ainda não existe pasta de E2E.
- **Obrigatório testar:** isolamento entre profissionais, pseudonimização antes da IA (quando houver) e ausência de conteúdo sensível em logs.
- **Nenhum teste, fixture, exemplo ou seed usa dado real de paciente.** Só dados fictícios.

## Convenções de código

Resumo do `AGENTS.md` (seção 6) e da configuração real do projeto:

- **Python:** `snake_case` em arquivos, variáveis e funções; `PascalCase` em classes. Type hints em tudo (`mypy` em modo `strict`, conforme `pyproject.toml`). Ruff com linha de 100 colunas.
- **TypeScript/React:** `camelCase` em variáveis e funções; `PascalCase` em componentes; `kebab-case` em arquivos de pasta e feature.
- **Backend:** módulos com `models/`, `schemas/`, `routers/`, `services/`, `repositories/`. Service nunca faz query direta. Módulos se falam só por services. Nenhum módulo chama provedor de IA fora de `shared/ai`.
- **REST** em toda API; nomes de services e routers pela área de negócio.
- Comentários curtos e objetivos (o que faz e o que retorna; como funciona a regra de negócio). Código organizado em regions e em ordem alfabética quando fizer sentido.
- **UI:** todo componente genérico vive na biblioteca `libPersonal` (https://github.com/danifc123/libPersonal.git); o sistema só guarda telas e composições específicas. A lib ainda não é usada no frontend (`package.json` não a lista).

### Migrations

Alembic, em `backend/migrations/versions/`. Nunca edite uma migration já publicada. Tabela clínica nova precisa de `owner_id` e de política RLS (padrão das migrations `0003` a `0006`).

## Git

- `main` = produção; `dev` = desenvolvimento diário. **Nunca commite direto na `main`.**
- **Commits** em inglês, no padrão Conventional Commits (`feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, `test:`; o histórico também usa escopo, como `feat(patients):`). Um commit por mudança lógica; refactor separado de mudança de comportamento. A mensagem diz o porquê.
- **Antes de commitar**, mostre o diff ou o resumo para confirmação.
- **Merge de `dev` em `main`** ao fim do dia, depois de criar `backup/main-AAAA-MM-DD` a partir da `main` atual.
- **Tags** SemVer anotadas em marcos estáveis (`git tag -a vX.Y.Z -m "..."`), sempre com push da tag.
- Nunca commite segredos, chaves de API ou `.env`.

## Pull requests

[PERGUNTA: o `AGENTS.md` não define um modelo de descrição de pull request. Quer que eu proponha um (o que mudou, por quê, como testar, riscos)?]

## Definição de pronto

Uma mudança está pronta para revisão quando:

- [ ] A spec existe, foi aprovada e bate com o que foi entregue.
- [ ] Os testes foram escritos e passam (`make test`); o lint passa (`make lint`).
- [ ] Nada de dado real de paciente, segredo ou conteúdo sensível em código, teste ou log.
- [ ] A documentação afetada foi atualizada.
