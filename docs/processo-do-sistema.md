<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg">
  <img src="assets/banner-light.svg" alt="SaudIA: laudos para profissionais da saúde, com IA e revisão humana" width="100%">
</picture>
</div>

# Processo do sistema

Documento de apoio que **anota o processo** do SaudIA antes de desenhá-lo. Os diagramas do [README](../README.md) nascem daqui.

> **Fonte única das regras:** [`AGENTS.md`](../AGENTS.md). Este documento só reorganiza o que ele já define. Quando o `AGENTS.md` não define algo (por exemplo, em qual módulo cada etapa mora), o ponto aparece marcado como **a definir**.
>
> **Status:** o SaudIA está em desenvolvimento. O backend já implementa as etapas 1 a 5 do fluxo (contas, importação do modelo, revisão do template, conexão com o Drive), o índice de arquivos com associação manual ao paciente (parte da etapa 6) e o isolamento por RLS; o restante (confirmação dos arquivos antes de gerar, pseudonimização, geração, editor e exportação) **ainda não existe**. O fluxo abaixo é o **alvo de projeto**. Estado real: [README](../README.md) e [arquitetura](arquitetura.md).

## 1. Atores

| Ator | Papel no processo | Limites |
|---|---|---|
| **Admin** (dono do sistema) | Cadastra e gerencia contas, planos e acessos dos profissionais | Não vê conteúdo clínico |
| **Profissional** (médico, psicólogo, terapeuta ocupacional) | Importa modelos, marca fixo e variável, conecta o Drive, confirma arquivos, revisa e exporta o laudo | Só enxerga os seus próprios registros. 2FA obrigatório |
| **Paciente** (titular dos dados) | Não usa o sistema. É a pessoa cujos dados de saúde, **sensíveis**, aparecem nos laudos | Tem direito a exportação e exclusão dos dados e ao registro de consentimento |
| **IA** (provedor externo, Claude primeiro) | Lê o PDF do modelo e monta o template; preenche **apenas** os campos variáveis | Nunca recebe dado identificável sem pseudonimização. Gera rascunho, nunca laudo final. Chave própria de cada profissional |
| **Google Drive** | Fonte dos arquivos dos pacientes | Somente leitura. O escopo exato de permissão é pendência |

## 2. Etapas do fluxo

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/fluxo-laudo-dark.svg">
  <img src="assets/fluxo-laudo-light.svg" alt="Fluxo do laudo em dez etapas, do cadastro da conta à exportação em PDF ou Word." width="100%">
</picture>

| # | Etapa | Quem age | Módulo (conforme o `AGENTS.md`) | Fila? | Barreira de privacidade |
|:-:|---|---|---|:-:|---|
| 1 | O admin cadastra a conta do profissional | Admin | `organizations` (contas e planos) e `identity` (login, roles) | Não | Admin sem acesso clínico |
| 2 | O profissional importa o PDF do modelo de laudo | Profissional | `templates` | **Sim** (importar PDF) | Registros do profissional isolados |
| 3 | A IA lê o PDF visualmente e monta o template estruturado (layout, fontes, cores, logo, tabelas, campos) | IA | `templates` via `shared/ai` | **Sim** | Chave de IA do profissional, criptografada |
| 4 | O profissional revisa o template e marca o que é **fixo** e o que é **variável** por paciente | Profissional | `templates` | Não | Revisão humana |
| 5 | O profissional conecta a pasta do Google Drive | Profissional | `integrations` | **Sim** (ler Drive) | Somente leitura |
| 6 | O sistema mostra **quais arquivos serão usados** e o profissional confirma. Arquivos fora do padrão `Nome do Paciente - 0123.pdf` vão para a lista de **não identificados**, associados manualmente | Profissional | **a definir** | Não | A IA nunca decide o dono de um arquivo |
| 7 | Pseudonimização: nome, CPF e outros identificadores viram códigos (`[PACIENTE_1]`). Só o necessário é enviado | Sistema | **a definir** | Faz parte da geração | Pseudonimização antes da IA |
| 8 | A IA preenche **apenas os campos variáveis**. O layout vem do template | IA | `shared/ai` (interface do provedor) | **Sim** (gerar laudo) | Sem log de conteúdo |
| 9 | Os códigos são restaurados e o rascunho abre no editor interno. O profissional revisa, ajusta e aprova | Profissional | `reports` | Não | Revisão humana obrigatória |
| 10 | O profissional exporta em **PDF ou Word** | Profissional | `reports` | Não | Só após aprovação |

Observações:

- Na etapa 2, o PDF vira template **uma vez por modelo** (importação). A cada paciente acontece só a geração (etapas 6 a 9).
- Um profissional pode ter **vários modelos** (avaliação, evolução, alta etc.).
- A ordem exata das mensagens entre os componentes (diagrama de sequência) é **ilustrativa**: o `AGENTS.md` define as regras, não o contrato interno.

## 3. Onde cada módulo entra

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/modulos-dark.svg">
  <img src="assets/modulos-light.svg" alt="Mapa dos módulos do SaudIA e suas responsabilidades." width="100%">
</picture>

| Módulo | Responsabilidade | Entra em |
|---|---|---|
| `compliance` | Auditoria, consentimento, exportação e exclusão de dados (LGPD) | Transversal: registra quem acessou o quê, sem o conteúdo |
| `identity` | Login, JWT, 2FA, roles (admin, profissional) | Etapa 1 e todo acesso autenticado |
| `integrations` | Google Drive e futuras fontes de dados | Etapa 5 |
| `organizations` | Clínicas, planos e contas. **Sem acesso a dados clínicos** | Etapa 1 |
| `patients` | Pacientes de cada profissional | Dados usados nas etapas 6 a 9 |
| `reports` | Geração, editor, revisão e exportação do laudo | Etapas 9 e 10 |
| `templates` | Modelos de laudo, importação do PDF, campos fixos e variáveis | Etapas 2 a 4 |
| `shared/ai` | Interface do provedor de IA. **Nenhum módulo chama o provedor direto** | Etapas 3 e 8 |

Regras de comunicação:

- Todos os módulos têm a mesma estrutura: `models/`, `schemas/`, `routers/`, `services/`, `repositories/`.
- O **repository** isola o acesso a dados. Services nunca fazem query direta.
- Módulos se falam **só por interfaces públicas (services)**. Nunca acessam tabelas ou repositories de outro módulo.
- Monólito modular: um backend, sem microserviços.

## 4. O que roda na fila

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/fila-tarefas-dark.svg">
  <img src="assets/fila-tarefas-light.svg" alt="Fila de tarefas em tabela do PostgreSQL consumida por um worker." width="100%">
</picture>

Tarefas pesadas rodam em segundo plano, **nunca na requisição**:

1. **Importar o PDF** do modelo (e montar o template com a IA).
2. **Ler o Drive**.
3. **Gerar o laudo**.

A fila é uma **tabela no PostgreSQL** consumida por um **worker**. Migrar para Redis só se o volume crescer.

## 5. Barreiras de privacidade (LGPD)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/isolamento-lgpd-dark.svg">
  <img src="assets/isolamento-lgpd-light.svg" alt="Duas camadas de isolamento e outras barreiras de privacidade." width="100%">
</picture>

| Barreira | Onde atua |
|---|---|
| **Duas camadas de isolamento** | Row-Level Security no PostgreSQL **e** filtro pelo profissional logado na aplicação |
| **Admin sem acesso clínico** | Admin gerencia contas, planos e acessos |
| **Chave de IA própria** | Criptografada no banco, nunca vai ao navegador, nunca aparece em log |
| **Pseudonimização antes da IA** | Etapa 7: identificadores viram códigos e são restaurados no laudo |
| **Sem log de conteúdo** | Nenhum texto de laudo, dado de paciente ou prompt em log. A auditoria registra quem acessou o quê |
| **Autenticação** | E-mail e senha, JWT, roles e 2FA obrigatório para profissionais |
| **Revisão humana** | Etapa 9: a IA gera rascunho, nunca laudo final |
| **Direitos do titular** | Exportação e exclusão de dados e registro de consentimento (`compliance`) |
| **Dados de teste** | Somente fictícios. Nenhum dado real de paciente em teste, fixture, exemplo ou seed |

Testes obrigatórios: isolamento entre profissionais, pseudonimização antes da IA e ausência de conteúdo sensível em logs.

## 6. Pseudonimização, em detalhe

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/pseudonimizacao-dark.svg">
  <img src="assets/pseudonimizacao-light.svg" alt="O nome fictício Maria Exemplo vira [PACIENTE_1] antes da IA e é restaurado no rascunho." width="100%">
</picture>

Os exemplos usam apenas dados **fictícios** ("Maria Exemplo", `[PACIENTE_1]`).

## 7. Mapa de diagramas e fontes

| Diagrama | Arquivo | Baseado em |
|---|---|---|
| Fluxo ponta a ponta | `assets/fluxo-laudo-*.svg`, `assets/gifs/fluxo-laudo.gif` | Seção 2 |
| Arquitetura | `assets/arquitetura-*.svg` | Seções 3 e 4 do `AGENTS.md` |
| Módulos | `assets/modulos-*.svg` | Seção 3 |
| Sequência de geração | `assets/sequencia-geracao-*.svg` | Seções 2 e 4 (ilustrativa) |
| Isolamento LGPD | `assets/isolamento-lgpd-*.svg` | Seção 5 |
| Fila | `assets/fila-tarefas-*.svg` | Seção 4 |
| Pseudonimização | `assets/pseudonimizacao-*.svg`, `assets/gifs/pseudonimizacao.gif` | Seção 6 |
| Desenvolvimento | `assets/desenvolvimento-*.svg` | Seções 7 a 9 do `AGENTS.md` |
| Roadmap | `assets/roadmap-*.svg` | Proposta `fundacao-do-projeto` e escopo do MVP |

## 8. Pontos que o `AGENTS.md` ainda não define

- Em qual módulo ficam a **confirmação de arquivos** (etapa 6) e a **pseudonimização** (etapa 7).
- O **escopo de permissão do Google Drive** (mínimo necessário).
- A biblioteca do **editor interno** e a forma de exportar Word e PDF mantendo o layout.
- Os **termos de uso, o contrato de tratamento de dados e o consentimento do paciente** (consultar advogado especialista em LGPD antes de vender).
