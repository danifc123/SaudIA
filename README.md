<div align="center">

<img src="docs/assets/gifs/hero.gif" alt="Animação conceitual do SaudIA: o PDF do modelo vai para a IA, que preenche só os campos variáveis; o profissional revisa e exporta em PDF ou Word." width="100%">

<br>

![Status](https://img.shields.io/badge/status-em%20desenvolvimento-F59E0B?style=for-the-badge)
![Backend](https://img.shields.io/badge/backend-fases%200%20a%204%20parcial-0F766E?style=for-the-badge)
![Licença](https://img.shields.io/badge/licen%C3%A7a-propriet%C3%A1ria%20%C2%B7%20privado-0B2A3C?style=for-the-badge)
![LGPD](https://img.shields.io/badge/LGPD-privacy%20by%20design-2DD4BF?style=for-the-badge&labelColor=0B2A3C)

![React](https://img.shields.io/badge/React-TypeScript-0B2A3C?logo=react&logoColor=61DAFB)
![FastAPI](https://img.shields.io/badge/FastAPI-Python-0B2A3C?logo=fastapi&logoColor=2DD4BF)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-RLS-0B2A3C?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-local%20%E2%86%92%20VPS%20BR-0B2A3C?logo=docker&logoColor=2496ED)
![pt-BR](https://img.shields.io/badge/idioma-pt--BR-0B2A3C)

**[O que é](#o-que-e)** · **[Como funciona](#como-funciona)** · **[Arquitetura](#arquitetura)** · **[Privacidade](#privacidade)** · **[Status](#status)** · **[Instalação](#instalacao)** · **[Desenvolvimento](#desenvolvimento)** · **[Contribuição](#contribuicao)**

</div>

> [!IMPORTANT]
> **Honestidade de status.** O SaudIA está **em desenvolvimento**. O **backend** já implementa login com 2FA, gestão de contas, pacientes com isolamento por RLS, credencial de IA por profissional, fila de tarefas com worker, importação de modelos de laudo e conexão com o Google Drive (seis mudanças do OpenSpec arquivadas). **Ainda não existem** a geração do laudo, o editor, a exportação em PDF e Word, a pseudonimização, a auditoria (`compliance`) e as telas: o frontend é só uma página inicial. Os diagramas e animações são **ilustrações conceituais**, não capturas de tela. A API é privada. Detalhes e evidências: [`docs/`](docs/).

## Sumário

1. [O que é](#o-que-e)
2. [Como funciona](#como-funciona)
3. [Arquitetura](#arquitetura)
4. [Privacidade e segurança (LGPD)](#privacidade)
5. [Status e roadmap](#status)
6. [Instalação e comandos](#instalacao)
7. [Fluxo de desenvolvimento](#desenvolvimento)
8. [Contribuição e decisões pendentes](#contribuicao)

---

<a id="o-que-e"></a>

## O que é

**SaudIA** é um SaaS que gera **laudos** para profissionais da saúde: **médicos, psicólogos e terapeutas ocupacionais**.

O problema: cada profissional já tem o seu modelo de laudo (um PDF com layout, logo, tabelas e campos) e gasta tempo redigindo, a cada paciente, um documento que segue sempre a mesma estrutura.

A proposta:

| | Princípio | Na prática |
|---|---|---|
| 🎨 | **O layout é do profissional** | A IA lê o PDF do modelo visualmente e monta um template estruturado (fontes, cores, logo, tabelas, campos). |
| ✍️ | **A IA só preenche o variável** | O que é fixo no modelo não muda. A IA preenche apenas os campos marcados como variáveis. |
| 🧑‍⚕️ | **O humano decide** | A IA gera **rascunho, nunca laudo final**. O profissional revisa num editor interno e só então exporta. |
| 🔐 | **Privacidade primeiro** | Dado de saúde é dado sensível (LGPD). Isolamento, pseudonimização e auditoria são regras de base. |

Primeira usuária prevista: uma terapeuta ocupacional (piloto). Depois, a clínica onde ela trabalha.

<a id="como-funciona"></a>

## Como funciona

<div align="center">
<img src="docs/assets/gifs/fluxo-laudo.gif" alt="Animação do fluxo em dez etapas: o admin cadastra a conta; o profissional importa o PDF do modelo; a IA monta o template; o profissional marca fixo e variável; conecta o Drive; confirma os arquivos; os dados são pseudonimizados; a IA preenche os campos variáveis; o profissional revisa o rascunho; exporta em PDF ou Word." width="100%">
<br><sub>Ilustração conceitual do fluxo ponta a ponta. Etapas marcadas como "fila" rodam em segundo plano.</sub>
</div>

### O fluxo em 6 blocos

| # | Bloco | Quem | Observação |
|:-:|---|---|---|
| 1 | **Cadastro da conta** | Admin (dono do sistema) | Gerencia contas, planos e acessos. Não vê conteúdo clínico. |
| 2 | **Importação do modelo** | Profissional + IA | Envia o PDF; a IA monta o template (layout, fontes, cores, logo, tabelas, campos). Roda em segundo plano. |
| 3 | **Fixo × variável** | Profissional | Revisa o template e marca o que é fixo e o que muda por paciente. |
| 4 | **Fonte de dados** | Profissional | Conecta o Google Drive (somente leitura) e confirma **quais arquivos** serão usados. |
| 5 | **Geração do rascunho** | IA | Preenche apenas os campos variáveis, com dados pseudonimizados. |
| 6 | **Revisão e exportação** | Profissional | Edita no editor interno, aprova e exporta em **PDF ou Word**. |

Detalhamento etapa a etapa, atores e barreiras de privacidade: [`docs/processo-do-sistema.md`](docs/processo-do-sistema.md).

### Sequência de geração

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/sequencia-geracao-dark.svg">
  <img src="docs/assets/sequencia-geracao-light.svg" alt="Sequência: o profissional confirma os arquivos e pede o rascunho; reports enfileira a tarefa; o worker pseudonimiza os dados; shared/ai pede o preenchimento ao provedor de IA só com o necessário; os identificadores são restaurados e o rascunho é salvo para revisão." width="100%">
</picture>

<details>
<summary><b>📁 Como os arquivos do paciente são associados</b></summary>

<br>

- Convenção de nome: `Nome do Paciente - 0123.pdf`. O número é opcional e só obrigatório quando há nomes repetidos.
- Arquivos fora do padrão vão para uma lista de **não identificados**, associados **manualmente** pelo profissional.
- A IA **nunca** decide a qual paciente um arquivo pertence.
- Antes de gerar o laudo, o sistema mostra **quais arquivos serão usados** e o profissional confirma.
- Um profissional pode ter vários modelos (avaliação, evolução, alta etc.).

</details>

<a id="arquitetura"></a>

## Arquitetura

**Monólito modular**: um único backend dividido em módulos independentes. Sem microserviços.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/arquitetura-dark.svg">
  <img src="docs/assets/arquitetura-light.svg" alt="Arquitetura: o frontend React fala REST com o backend FastAPI, organizado em módulos e na camada shared/ai; o backend usa PostgreSQL e uma fila em tabela consumida por um worker; integrations lê o Google Drive somente leitura e shared/ai fala com o provedor de IA." width="100%">
</picture>

### Módulos

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/modulos-dark.svg">
  <img src="docs/assets/modulos-light.svg" alt="Mapa dos sete módulos (compliance, identity, integrations, organizations, patients, reports, templates) e da camada shared/ai, com a responsabilidade de cada um." width="100%">
</picture>

| Módulo | Responsabilidade |
|---|---|
| `compliance` | Auditoria, consentimento, exportação e exclusão de dados (LGPD) |
| `identity` | Login, JWT, 2FA, roles (admin, profissional) |
| `integrations` | Google Drive e futuras fontes de dados |
| `organizations` | Clínicas, planos e contas. **Sem acesso a dados clínicos** |
| `patients` | Pacientes de cada profissional |
| `reports` | Geração, editor, revisão e exportação do laudo |
| `templates` | Modelos de laudo, importação do PDF, campos fixos e variáveis |
| `shared/ai` | Interface do provedor de IA (camada compartilhada) |

### Como os módulos se comunicam

- Cada módulo tem a mesma estrutura: `models/`, `schemas/`, `routers/`, `services/`, `repositories/`.
- O **repository** isola o acesso a dados. Services nunca fazem query direta.
- Módulos conversam **apenas por interfaces públicas (services)**. Nunca acessam tabelas ou repositories de outro módulo.
- **`shared/ai`** define a interface do provedor de IA. Nenhum módulo chama um provedor diretamente, então trocar de provedor é uma mudança isolada.

### Fila de tarefas

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/fila-tarefas-dark.svg">
  <img src="docs/assets/fila-tarefas-light.svg" alt="A requisição REST enfileira a tarefa em uma tabela do PostgreSQL e responde que foi aceita; um worker consome as tarefas de importar PDF, ler o Drive e gerar laudo e salva o resultado no banco." width="100%">
</picture>

Tarefas pesadas (importar PDF, ler o Drive, gerar laudo) rodam em segundo plano numa **fila em tabela do PostgreSQL**, consumida por um worker. Migrar para Redis só se o volume justificar.

### Stack

| Camada | Tecnologia |
|---|---|
| Frontend | React + TypeScript |
| Backend | Python + FastAPI |
| Banco | PostgreSQL (SQLAlchemy + Alembic) |
| Fila de tarefas | Tabela no PostgreSQL com worker |
| IA | Provedor trocável por abstração. Primeiro: Claude (API) |
| Infra | Docker. Local, depois VPS no Brasil (piloto), depois nuvem gerenciada |
| Idioma e região | Somente pt-BR. Dados armazenados no Brasil |
| Qualidade | ESLint, Ruff, mypy, pytest, Vitest, Playwright, GitHub Actions |

### Escopo do MVP

| ✅ Dentro | 🔜 Fora (fases futuras) |
|---|---|
| Login com 2FA | Chat livre sobre o paciente |
| Um ou mais modelos de laudo por profissional | Painel admin avançado |
| Conexão com uma pasta do Drive | Vínculo de registros entre profissionais |
| Geração do rascunho | |
| Editor interno | |
| Exportação em PDF e Word | |

<a id="privacidade"></a>

## Privacidade e segurança (LGPD)

Dados de saúde são dados pessoais **sensíveis**. Estas regras são inegociáveis no projeto.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/isolamento-lgpd-dark.svg">
  <img src="docs/assets/isolamento-lgpd-light.svg" alt="Duas camadas de isolamento: filtro pelo profissional logado na aplicação e Row-Level Security no PostgreSQL. O profissional A lê só os seus registros; o profissional B e o admin não alcançam registros clínicos de A. Outras barreiras: chave de IA criptografada, pseudonimização, ausência de log de conteúdo e 2FA obrigatório." width="100%">
</picture>

<div align="center">
<img src="docs/assets/gifs/pseudonimizacao.gif" alt="Animação com dados fictícios: o nome Maria Exemplo e o CPF viram códigos como [PACIENTE_1] no sistema; a IA recebe só os códigos e preenche os campos; os códigos são restaurados e o rascunho abre para revisão humana." width="100%">
<br><sub>Pseudonimização antes da IA. Todos os exemplos são fictícios.</sub>
</div>

<br>

| 🛡️ Regra | Como será aplicada |
|---|---|
| **Isolamento entre profissionais** | Cada profissional tem seus próprios registros, invisíveis entre si, mesmo que atendam a mesma pessoa. |
| **Duas camadas de isolamento** | Row-Level Security no PostgreSQL (o banco recusa leitura de outro dono) **e** filtro pelo profissional logado na aplicação. |
| **Admin sem acesso clínico** | O admin gerencia contas, planos e acessos. Não vê conteúdo clínico. |
| **IA com chave própria** | Cada profissional informa a sua chave. Ela é criptografada no banco, nunca vai ao navegador e nunca aparece em log. |
| **Pseudonimização antes da IA** | Nome, CPF e outros identificadores viram códigos (`[PACIENTE_1]`) e são restaurados no laudo. Só o necessário é enviado. |
| **Sem log de conteúdo** | Nada de texto de laudo, dados de paciente ou prompts em log. A auditoria registra quem acessou o quê, sem o conteúdo. |
| **Autenticação forte** | E-mail e senha, JWT, roles e **2FA obrigatório** para profissionais. |
| **Direitos do titular** | Exportação e exclusão de dados a pedido do paciente e registro de consentimento. |
| **Revisão humana obrigatória** | A IA gera rascunho; o profissional sempre revisa e aprova antes de emitir. |
| **Sem dados reais em teste** | Nenhum teste, fixture, exemplo ou seed usa dado real de paciente. |
| **Segredos fora do repositório** | Chaves, tokens e `.env` nunca são commitados. |
| **Dados reais só em ambiente adequado** | Apenas VPS ou nuvem no Brasil, com disco criptografado e backup. Nunca servidor doméstico. |

Testes obrigatórios para essas garantias: isolamento entre profissionais (incluindo RLS), pseudonimização antes da IA e ausência de conteúdo sensível em logs.

<a id="status"></a>

## Status e roadmap

Legenda: ✅ Concluído · 🔎 Implementado, em verificação · 📝 Planejado

### Estado atual

Baseado no código e nas mudanças arquivadas em `openspec/changes/archive/` (leitura do repositório em 2026-12-14). Em 2026-12-14 foram executados `ruff`, `mypy`, ESLint, `tsc`, os 530 testes do backend (unitários e de integração) e os 2 do frontend: todos passaram. O workflow de CI e o `docker compose up` completo (com `backend` e `worker`) **não** foram executados.

| Item | Status |
|---|:-:|
| Regras, arquitetura e escopo (`AGENTS.md`) | ✅ |
| Configuração do OpenSpec e 18 specs vigentes | ✅ |
| Fundação: Docker Compose (`db`, `backend`, `worker`), `Makefile`, Alembic, CI escrito | ✅ |
| `identity`: login, 2FA TOTP, refresh token, roles, gestão de contas e CLI | ✅ |
| `patients` com RLS (Row-Level Security) | ✅ |
| `shared/ai` (Anthropic, Gemini, OpenAI, compatível) e credencial de IA por profissional | ✅ |
| Fila de tarefas em tabela e worker | ✅ |
| `templates`: importação do PDF, revisão e confirmação do modelo | ✅ |
| `integrations`: conexão com o Google Drive (somente leitura), índice de arquivos e associação a pacientes | ✅ |
| Frontend: Vite, React e TypeScript, só a página inicial | 🔎 |
| `reports`: geração do rascunho, editor, exportação em PDF e Word | 📝 |
| Pseudonimização antes da IA | 📝 |
| `compliance` (auditoria, consentimento, exportação e exclusão) e `organizations` | 📝 |
| Varredura de dependências e de segredos no CI | 📝 |

### Roadmap por fases

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/roadmap-dark.svg">
  <img src="docs/assets/roadmap-light.svg" alt="Roadmap: Fase 0 fundação, implementada e em verificação; fases planejadas 1 identity, 2 patients com RLS, 3 shared/ai e templates, 4 integrations e reports." width="100%">
</picture>

| Fase | Entrega | Status |
|:-:|---|:-:|
| **0** | **Fundação**: estrutura do monorepo, Docker, `Makefile`, base do backend e frontend, CI (`fundacao-do-projeto`) | ✅ |
| **1** | **`identity`**: login, JWT, 2FA e roles (`identity-jwt-2fa`) | ✅ |
| **2** | **`patients` + RLS**: pacientes por profissional e isolamento no banco (`patients-rls`) | ✅ |
| **3** | **`shared/ai` + `templates`**: abstração do provedor, fila, importação do PDF, campos fixos e variáveis (`ai-foundation`, `templates-import`) | ✅ |
| **4** | **`integrations` + `reports`**: Google Drive (`drive-integration`, ✅); geração, editor, revisão e exportação (📝) | 🔎 |

> O detalhamento de cada fase será feito como mudanças do OpenSpec; este roadmap pode ser refinado ao longo do caminho.

<a id="instalacao"></a>

## Instalação e comandos

> [!NOTE]
> Os comandos abaixo vêm do `Makefile`, do `docker-compose.yml` e do CI. Lint e testes foram verificados rodando os mesmos comandos do `Makefile` diretamente (o próprio `make`, `make migrate` e `docker compose up` completo **não** foram executados). Se a porta `5433` do host estiver ocupada por outro PostgreSQL, os testes de integração falham com "password authentication failed": veja o [CONTRIBUTING](CONTRIBUTING.md#testes-de-integracao-e-conflito-de-porta). O Compose sobe `db`, `backend` e `worker`; **não há** serviço de frontend nele. A API do SaudIA é **privada**: não há API pública. Referência dos endpoints: [`docs/api.md`](docs/api.md).

### Pré-requisitos

- Docker e Docker Compose
- Git
- `make` (no Windows: `winget install GnuWin32.Make`)
- Python 3.13 e Node 24 para rodar lint e testes fora do contêiner
- Um arquivo `.env` criado a partir de `.env.example` (variáveis de ambiente; **nunca** commitar o `.env`)

### Comandos

```bash
cp .env.example .env     # ajuste os valores localmente; nao commite
docker compose up        # sobe PostgreSQL (porta 5433 no host), backend (porta 8000) e worker
curl localhost:8000/health

make migrate             # aplica as migracoes do banco (no contêiner do backend)
make lint                # Ruff, mypy, ESLint e tsc
make test                # sobe o banco e roda testes do backend e do frontend
```

`make lint` e `make test` usam o ambiente virtual do backend. Crie-o uma vez:

```bash
cd backend && python -m venv .venv && .venv/Scripts/pip install -e ".[dev]"   # Linux/macOS: .venv/bin/pip
cd ../frontend && npm install
```

### Estrutura de pastas

Estrutura real em [`docs/arquitetura.md`](docs/arquitetura.md). Abaixo, o alvo do `AGENTS.md`; hoje existem os módulos `identity`, `integrations`, `patients` e `templates`.

```text
SaudIA/
├── AGENTS.md
├── CLAUDE.md
├── Makefile
├── docker-compose.yml
├── backend/
│   ├── app/
│   │   ├── main.py  config.py  database.py  dependencies.py
│   │   ├── modules/
│   │   │   └── compliance/ identity/ integrations/ organizations/
│   │   │       patients/ reports/ templates/
│   │   │       (cada um: models/ schemas/ routers/ services/ repositories/)
│   │   └── shared/          (segurança, criptografia, base de provedor de IA)
│   ├── tests/  (unit/ integration/ e2e/)
│   └── Dockerfile
└── frontend/
    └── src/features/        (uma pasta por funcionalidade)
```

As pastas dos módulos são criadas apenas quando necessárias.

<a id="desenvolvimento"></a>

## Fluxo de desenvolvimento

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/desenvolvimento-dark.svg">
  <img src="docs/assets/desenvolvimento-light.svg" alt="Fluxo de desenvolvimento: OpenSpec, TDD, qualidade local com make lint e make test, Git em dev e CI. De dev vai para main ao fim do dia, com backup da main antes do merge e tags SemVer nos marcos." width="100%">
</picture>

| Prática | Como |
|---|---|
| **TDD** | Teste que falha, implementação mínima, refatoração. Não avançar com testes quebrando. |
| **Padrão AAA** | Arrange, Act, Assert, separados visualmente, com nomes explícitos (ex.: `deveria_recusar_leitura_quando_paciente_pertence_a_outro_profissional`). |
| **Tipos de teste** | Unitário (pytest, Vitest), integração (pytest com PostgreSQL real em container, cobrindo RLS) e E2E (Playwright: login com 2FA, importar modelo, gerar e revisar laudo). |
| **Bug corrigido** | Ganha teste de regressão **antes** do fix. |
| **Spec-driven** | Mudanças planejadas com [OpenSpec](openspec/config.yaml): proposta, specs (Given/When/Then), design e tarefas ordenadas test-first. |
| **Qualidade** | ESLint (frontend); Ruff e mypy (Python); Alembic (migrações). |
| **Clean Code** | Funções pequenas, comentários curtos e objetivos, código em regions e em ordem alfabética quando fizer sentido. |

<a id="contribuicao"></a>

## Contribuição e decisões pendentes

### Fluxo de Git

- Repositório privado (monorepo com `backend/` e `frontend/`).
- `main` = produção; `dev` = desenvolvimento diário. **Nunca commitar direto na `main`.**
- Merge de `dev` para `main` ao fim do dia, depois de criar `backup/main-AAAA-MM-DD` a partir da `main` atual.
- **Conventional Commits em inglês** (`feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, `test:`).
- Tags SemVer anotadas em marcos estáveis, sempre com push da tag.
- O diff ou resumo é mostrado para confirmação antes de cada commit.

Este é um projeto privado. As regras completas estão em [`AGENTS.md`](AGENTS.md), a fonte única de verdade.

### Decisões pendentes

| Pendência | O que falta |
|---|---|
| Escopo de permissão do Google Drive | Avaliar a verificação exigida pelo Google e escolher o mínimo necessário |
| Editor interno | Escolher a biblioteca de texto rico e a forma de exportar Word e PDF mantendo o layout |
| Termos de uso, contrato de tratamento de dados e consentimento | Consultar advogado especialista em LGPD antes de vender |
| Provedor de IA padrão | Sugestão: Claude, com a abstração pronta para outros |
| Vínculo de registros entre profissionais da clínica | Só no futuro, com consentimento explícito do paciente |

### Documentação

- [`CONTRIBUTING.md`](CONTRIBUTING.md): ambiente, fluxo de trabalho, testes, convenções e Git.
- [`docs/arquitetura.md`](docs/arquitetura.md): módulos, camadas, RLS, fila e o que ainda não existe.
- [`docs/api.md`](docs/api.md): referência dos endpoints.
- [`docs/modelo-de-dados.md`](docs/modelo-de-dados.md): tabelas, constraints e migrations.
- [`docs/configuracao.md`](docs/configuracao.md): variáveis de ambiente.
- [`docs/seguranca-e-privacidade.md`](docs/seguranca-e-privacidade.md): onde ficam os dados, o que sai do sistema e o que falta.
- [`docs/adr/`](docs/adr/README.md): decisões de arquitetura.
- [`docs/processo-do-sistema.md`](docs/processo-do-sistema.md): atores, etapas, módulos, fila e barreiras LGPD.
- [`docs/assets/README.md`](docs/assets/README.md): design system (paleta, tipografia, ícones).

<div align="center">

**SaudIA** · Software proprietário, todos os direitos reservados · Documento em evolução junto com o projeto

<sub>Todos os exemplos usam dados fictícios (ex.: "Maria Exemplo", `[PACIENTE_1]`).</sub>

</div>
