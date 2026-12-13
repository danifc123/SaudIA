<div align="center">

<img src="docs/assets/banner.svg" alt="SaudIA: laudos para profissionais da saúde, com IA e revisão humana" width="100%">

<br>

![Status](https://img.shields.io/badge/status-em%20planejamento-F59E0B?style=for-the-badge)
![Fase](https://img.shields.io/badge/fase-0%20Funda%C3%A7%C3%A3o-0F766E?style=for-the-badge)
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
> **Honestidade de status:** o SaudIA está na **fase de planejamento**. As regras, a arquitetura e o roadmap já estão definidos (ver [`AGENTS.md`](AGENTS.md)), mas **ainda não existe código de aplicação**. Tudo que este README descreve como funcionalidade é **alvo de projeto**, não produto entregue. Diagramas e ilustrações são **conceito**, não capturas de tela.

<div align="center"><img src="docs/assets/divider.svg" alt="" width="60%"></div>

## Sumário

1. [O que é](#o-que-e)
2. [Como funciona](#como-funciona)
3. [Arquitetura](#arquitetura)
4. [Privacidade e segurança (LGPD)](#privacidade)
5. [Status e roadmap](#status)
6. [Instalação e comandos](#instalacao)
7. [Fluxo de desenvolvimento](#desenvolvimento)
8. [Contribuição e decisões pendentes](#contribuicao)

<a id="o-que-e"></a>
<img src="docs/assets/section-o-que-e.svg" alt="Seção: O que é o SaudIA" width="100%">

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
<img src="docs/assets/section-como-funciona.svg" alt="Seção: Como funciona" width="100%">

<div align="center">
<img src="docs/assets/flow.svg" alt="Fluxo animado em seis etapas: o admin cadastra o profissional; o profissional importa o PDF e a IA monta o template; marca campos fixos e variáveis; conecta o Google Drive; a IA preenche só os campos variáveis; revisão humana e exportação em PDF ou Word." width="100%">
<br><sub>Ilustração conceitual do fluxo principal.</sub>
</div>

### O fluxo em 6 passos

| # | Passo | Quem | Observação |
|:-:|---|---|---|
| 1 | **Cadastro da conta** | Admin (dono do sistema) | Gerencia contas, planos e acessos. Não vê conteúdo clínico. |
| 2 | **Importação do modelo** | Profissional + IA | Envia o PDF; a IA monta o template (layout, fontes, cores, logo, tabelas, campos). Roda em segundo plano. |
| 3 | **Fixo × variável** | Profissional | Revisa o template e marca o que é fixo e o que muda por paciente. |
| 4 | **Fonte de dados** | Profissional | Conecta o Google Drive (somente leitura). Confirma **quais arquivos** serão usados. |
| 5 | **Geração do rascunho** | IA | Preenche apenas os campos variáveis, com dados pseudonimizados. |
| 6 | **Revisão e exportação** | Profissional | Edita no editor interno, aprova e exporta em **PDF ou Word**. |

### Diagrama do fluxo do laudo

```mermaid
flowchart LR
    A[Admin cadastra o profissional] --> B[Profissional importa o PDF do modelo]
    B --> C[IA monta o template estruturado]
    C --> D[Profissional marca campos fixos e variaveis]
    D --> E[Conecta a pasta do Google Drive]
    E --> F[Sistema lista os arquivos do paciente]
    F --> G{Profissional confirma os arquivos?}
    G -- Nao --> F
    G -- Sim --> H[IA preenche somente os campos variaveis]
    H --> I[Rascunho no editor interno]
    I --> J{Profissional aprova?}
    J -- Ajustar --> I
    J -- Sim --> K[Exporta em PDF ou Word]
```

<details>
<summary><b>📁 Como os arquivos do paciente são associados</b></summary>

<br>

- Convenção de nome: `Nome do Paciente - 0123.pdf`. O número é opcional e só obrigatório quando há nomes repetidos.
- Arquivos fora do padrão vão para uma lista de **não identificados**, associados **manualmente** pelo profissional.
- A IA **nunca** decide a qual paciente um arquivo pertence.
- Um profissional pode ter vários modelos (avaliação, evolução, alta etc.).

</details>

<a id="arquitetura"></a>
<img src="docs/assets/section-arquitetura.svg" alt="Seção: Arquitetura" width="100%">

**Monólito modular**: um único backend dividido em módulos independentes. Sem microserviços.

```mermaid
flowchart TB
    FE[Frontend React + TypeScript] -->|REST| API[Backend FastAPI]
    subgraph MON[Monolito modular]
        direction TB
        ID[identity]
        OR[organizations]
        PA[patients]
        TE[templates]
        IN[integrations]
        RE[reports]
        CO[compliance]
        AI[shared/ai]
    end
    API --> MON
    RE -->|via service| TE
    RE -->|via service| PA
    RE -->|via service| IN
    TE -.->|interface do provedor| AI
    RE -.->|interface do provedor| AI
    AI -.-> LLM[Provedor de IA - Claude primeiro]
    MON --> DB[(PostgreSQL com RLS)]
    MON --> Q[(Fila de tarefas em PostgreSQL)]
    Q --> W[Worker em segundo plano]
    IN -->|somente leitura| GD[Google Drive]
```

### Módulos

| Módulo | Responsabilidade |
|---|---|
| `compliance` | Auditoria, consentimento, exportação e exclusão de dados (LGPD) |
| `identity` | Login, JWT, 2FA, roles (admin, profissional) |
| `integrations` | Google Drive e futuras fontes de dados |
| `organizations` | Clínicas, planos e contas. **Sem acesso a dados clínicos** |
| `patients` | Pacientes de cada profissional |
| `reports` | Geração, editor, revisão e exportação do laudo |
| `templates` | Modelos de laudo, importação do PDF, campos fixos e variáveis |

### Como os módulos se comunicam

- Cada módulo tem a mesma estrutura: `models/`, `schemas/`, `routers/`, `services/`, `repositories/`.
- O **repository** isola o acesso a dados. Services nunca fazem query direta.
- Módulos conversam **apenas por interfaces públicas (services)**. Nunca acessam tabelas ou repositories de outro módulo.
- **`shared/ai`** define a interface do provedor de IA. Nenhum módulo chama um provedor diretamente, então trocar de provedor é uma mudança isolada.
- Tarefas pesadas (importar PDF, ler o Drive, gerar laudo) rodam em segundo plano numa **fila em tabela do PostgreSQL**, consumida por um worker. Migrar para Redis só se o volume justificar.

### Sequência de geração do laudo

```mermaid
sequenceDiagram
    actor P as Profissional
    participant R as reports (service)
    participant Q as Fila PostgreSQL
    participant W as Worker
    participant S as Pseudonimizacao
    participant AI as shared/ai
    participant L as Provedor de IA

    P->>R: Solicita rascunho e confirma os arquivos
    R->>Q: Enfileira a tarefa de geracao
    R-->>P: Aceito (processamento em segundo plano)
    Q->>W: Entrega a tarefa
    W->>S: Dados do paciente + campos variaveis
    S-->>W: Texto com codigos, ex. PACIENTE_1
    W->>AI: Pede preenchimento com a chave do profissional
    AI->>L: Envia somente o necessario, ja pseudonimizado
    L-->>AI: Campos preenchidos
    AI-->>W: Resultado
    W->>S: Restaura os identificadores
    W->>R: Salva o rascunho
    P->>R: Revisa e edita no editor interno
    P->>R: Aprova e exporta em PDF ou Word
```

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
<img src="docs/assets/section-privacidade.svg" alt="Seção: Privacidade e segurança" width="100%">

Dados de saúde são dados pessoais **sensíveis**. Estas regras são inegociáveis no projeto.

<div align="center">
<img src="docs/assets/pseudonimizacao.svg" alt="Ilustração conceitual: o nome fictício Maria Exemplo vira o código PACIENTE_1 antes de ir à IA e é restaurado no rascunho." width="90%">
</div>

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
<img src="docs/assets/section-status.svg" alt="Seção: Status e roadmap" width="100%">

Legenda: ✅ Concluído · 🚧 Em andamento · 📝 Planejado

### Estado atual

| Item | Status |
|---|:-:|
| Regras, arquitetura e escopo (`AGENTS.md`) | ✅ Concluído |
| Configuração do OpenSpec | ✅ Concluído |
| Código do backend | 📝 Planejado |
| Código do frontend | 📝 Planejado |
| Banco, migrações e RLS | 📝 Planejado |
| CI (lint, tipagem, testes, varredura de dependências e segredos) | 📝 Planejado |

### Roadmap por fases

| Fase | Entrega | Status |
|:-:|---|:-:|
| **0** | **Fundação**: estrutura do monorepo, Docker, `Makefile`, base do backend e frontend, CI (mudança `fundacao-do-projeto`) | 📝 Planejado |
| **1** | **`identity`**: login, JWT, 2FA e roles | 📝 Planejado |
| **2** | **`patients` + RLS**: pacientes por profissional e isolamento no banco | 📝 Planejado |
| **3** | **`shared/ai` + `templates`**: abstração do provedor, importação do PDF, campos fixos e variáveis | 📝 Planejado |
| **4** | **`integrations` + `reports`**: Google Drive, geração, editor, revisão e exportação | 📝 Planejado |

> O detalhamento de cada fase será feito como mudanças do OpenSpec; este roadmap pode ser refinado ao longo do caminho.

<a id="instalacao"></a>
<img src="docs/assets/section-instalacao.svg" alt="Seção: Instalação e comandos" width="100%">

> [!WARNING]
> **Alvo da Fase 0, disponível após a mudança `fundacao-do-projeto`.** Hoje o repositório ainda não tem `docker-compose.yml`, `Makefile` nem código. Os comandos abaixo descrevem o fluxo planejado e **ainda não funcionam**.

### Pré-requisitos (planejados)

- Docker e Docker Compose
- Git
- `make`
- Um arquivo `.env` criado a partir de `.env.example` (variáveis de ambiente; **nunca** commitar o `.env`)

### Comandos planejados

```bash
# Alvo da Fase 0 (ainda nao disponivel)
cp .env.example .env     # preencha os valores localmente; nao commite
docker compose up        # sobe backend, frontend, banco e worker

make test                # roda todos os testes
make lint                # linters e checagem de tipos
make migrate             # aplica as migracoes do banco
```

### Estrutura de pastas alvo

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

As pastas serão criadas apenas quando forem necessárias.

### API e documentação

A API do SaudIA é **privada**. A documentação visual deste repositório serve apenas para entender o projeto; não há API pública.

<a id="desenvolvimento"></a>
<img src="docs/assets/section-desenvolvimento.svg" alt="Seção: Fluxo de desenvolvimento" width="100%">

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
<img src="docs/assets/section-contribuicao.svg" alt="Seção: Contribuição e decisões pendentes" width="100%">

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
| Repositório privado no GitHub | Criar e vincular ao projeto local |
| Provedor de IA padrão | Sugestão: Claude, com a abstração pronta para outros |
| Vínculo de registros entre profissionais da clínica | Só no futuro, com consentimento explícito do paciente |

<div align="center">

<img src="docs/assets/divider.svg" alt="" width="60%">

**SaudIA** · Software proprietário, todos os direitos reservados · Documento em evolução junto com o projeto

<sub>Todos os exemplos usam dados fictícios (ex.: "Maria Exemplo", `[PACIENTE_1]`).</sub>

</div>
