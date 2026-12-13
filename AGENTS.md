# AGENTS.md — SaudIA

Fonte única das regras do projeto. Leia antes de escrever ou alterar código.

## 1. Visão geral

**SaudIA** é um SaaS que gera laudos para profissionais da saúde (médicos, psicólogos, terapeutas ocupacionais).

Fluxo principal:
1. O admin (dono do sistema) cadastra e gerencia as contas dos profissionais.
2. O profissional importa o PDF do seu modelo de laudo. A IA lê o PDF visualmente e monta um **template estruturado** (layout, fontes, cores, logo, tabelas, campos).
3. O profissional revisa o template e marca o que é **fixo** e o que é **variável** por paciente.
4. O profissional conecta a fonte de dados dos pacientes (Google Drive).
5. Ao emitir um laudo, a IA preenche **apenas os campos variáveis** com os dados do paciente. O layout vem do template.
6. O profissional **sempre revisa** o rascunho num editor interno e depois exporta em PDF ou Word.

Primeira usuária: uma terapeuta ocupacional (piloto). Depois, a clínica onde ela trabalha.

### MVP
Dentro: login com 2FA, um ou mais modelos de laudo por profissional, conexão com uma pasta do Drive, geração do rascunho, editor interno, exportação em PDF e Word.

Fora (fases futuras): chat livre sobre o paciente, painel admin avançado, vínculo de registros entre profissionais.

## 2. Stack

| Camada | Tecnologia |
|---|---|
| Frontend | React + TypeScript, componentes de UI vindos da lib própria `libPersonal` (ver seção 6) |
| Backend | Python + FastAPI |
| Banco | PostgreSQL (SQLAlchemy + Alembic) |
| Fila de tarefas | Tabela no PostgreSQL com worker (migrar para Redis só se crescer) |
| IA | Provedor trocável por abstração. Primeiro: Claude (API) |
| Infra | Docker. Local, depois VPS no Brasil (piloto), depois nuvem gerenciada |
| Idioma e região | Somente pt-BR. Dados armazenados no Brasil |

## 3. Arquitetura

**Monólito modular.** Um único backend dividido em módulos independentes. Não criar microserviços.

### Módulos (ordem alfabética)
| Módulo | Responsabilidade |
|---|---|
| `compliance` | Auditoria, consentimento, exportação e exclusão de dados (LGPD) |
| `identity` | Login, JWT, 2FA, roles (admin, profissional) |
| `integrations` | Google Drive e futuras fontes de dados |
| `organizations` | Clínicas, planos e contas. **Sem acesso a dados clínicos** |
| `patients` | Pacientes de cada profissional |
| `reports` | Geração, editor, revisão e exportação do laudo |
| `templates` | Modelos de laudo, importação do PDF, campos fixos e variáveis |

Camada de IA: `shared/ai` define a interface do provedor. Nenhum módulo chama um provedor de IA diretamente.

### Regras de arquitetura
- Cada módulo tem a mesma estrutura interna: `models/`, `schemas/`, `routers/`, `services/`, `repositories/`.
- **Repository** isola o acesso a dados. Services nunca fazem query direta.
- Módulos se comunicam só por interfaces públicas (services). **Nunca** acessar tabelas ou repositories de outro módulo.
- Funcionalidade nova = módulo novo ou extensão clara de um módulo existente.
- Tarefas pesadas (importar PDF, ler Drive, gerar laudo) rodam em segundo plano na fila, nunca na requisição.

### Estrutura de pastas

```
D:\SaudIA\
  AGENTS.md
  CLAUDE.md
  Makefile
  docker-compose.yml
  backend/
    app/
      main.py
      config.py
      database.py
      dependencies.py
      modules/
        compliance/ identity/ integrations/ organizations/
        patients/ reports/ templates/
          models/  schemas/  routers/  services/  repositories/
      shared/            (segurança, criptografia, base de provedor de IA)
    tests/
      unit/  integration/  e2e/
    Dockerfile
  frontend/
    src/
      features/          (uma pasta por funcionalidade)
```

A estrutura acima é o alvo. Criar pastas apenas quando forem necessárias.

## 4. Privacidade e segurança (LGPD)

Dados de saúde são dados pessoais **sensíveis**. Estas regras são inegociáveis.

- **Isolamento entre profissionais:** cada profissional tem seus próprios registros de paciente. Mesmo que dois atendam a mesma pessoa, os registros são separados e invisíveis entre si.
- **Duas camadas de isolamento:** Row-Level Security no PostgreSQL (o banco recusa leitura de outro dono) **e** filtro pelo profissional logado na aplicação.
- **O admin não vê conteúdo clínico.** Só gerencia contas, planos e acessos.
- **IA com chave própria:** cada profissional informa a sua chave de API. A chave é criptografada no banco, nunca vai ao navegador e nunca aparece em log.
- **Pseudonimização antes de enviar à IA:** nome, CPF e outros identificadores viram códigos (`[PACIENTE_1]`) e são restaurados no laudo. Enviar só o necessário.
- **Sem log de conteúdo:** nunca gravar texto de laudo, dados de paciente ou prompts em logs. A auditoria registra quem acessou o quê, sem o conteúdo.
- **Autenticação:** e-mail e senha, JWT, roles e 2FA obrigatório para profissionais.
- **Direitos do titular:** o sistema deve suportar exportação e exclusão de dados a pedido do paciente, e registrar consentimento.
- **Segredos:** nunca commitar chaves, tokens ou `.env`. Usar variáveis de ambiente.
- **Dados de teste:** **nenhum teste, fixture, exemplo ou seed pode usar dado real de paciente.** Só dados fictícios.
- **Dados reais só em ambiente adequado:** nunca em servidor doméstico. Dados reais apenas em VPS ou nuvem no Brasil, com disco criptografado e backup.
- **Revisão humana obrigatória:** a IA gera rascunho, nunca laudo final. O profissional sempre revisa e aprova antes de emitir.

## 5. Dados e integrações

- **Google Drive:** somente leitura. O escopo exato é pendência (ver seção 10).
- **Convenção de arquivos do paciente:** `Nome do Paciente - 0123.pdf`. O número de identificação é opcional e obrigatório só em caso de nomes repetidos.
- Arquivos que não seguem o padrão vão para uma lista de **não identificados**, associados manualmente pelo profissional. A IA nunca deve adivinhar o dono de um arquivo.
- Antes de gerar o laudo, o sistema mostra **quais arquivos serão usados** e o profissional confirma.
- Modelo de laudo em duas etapas: importação (uma vez por modelo, a IA monta o template) e geração (a cada paciente, a IA só preenche campos variáveis).
- Um profissional pode ter vários modelos de laudo (avaliação, evolução, alta etc.).

## 6. Convenções de código

- **Python:** snake_case para arquivos, variáveis e funções. PascalCase para classes.
- **TypeScript/React:** camelCase para variáveis e funções, PascalCase para componentes e classes, kebab-case para nomes de arquivo de pasta e feature.
- **Backend:** nomear services e routers pela área de negócio (módulo), separando por módulo para evitar duplicação.
- **REST** em todas as APIs.
- **Clean Code:** funções pequenas e enxutas, código organizado e separado por regions, conteúdo em ordem alfabética quando fizer sentido (imports, métodos, campos).
- **Comentários** curtos e objetivos: em funções, o que fazem e o que retornam. Em regras de negócio, como funcionam.
- Seguir sempre a convenção atual da versão em uso de cada framework.
- Nível de código sênior/pleno. Nada que pareça código de iniciante.

### Biblioteca de componentes (`libPersonal`)
Repositório: https://github.com/danifc123/libPersonal.git. É a lib de UI própria do Daniel, usada para padronizar todos os sistemas dele.
- **Todo componente de UI vive na lib.** Precisou de um componente novo? Crie na `libPersonal` primeiro, publique uma versão (tag SemVer) e só então importe no frontend do SaudIA.
- **Nunca criar componente de UI genérico dentro do sistema.** Alterações em componentes existentes também são feitas na lib e propagadas por nova versão.
- **O que fica no sistema:** telas, regras e composições específicas do SaudIA (ex.: tela de revisão do laudo). Elas montam componentes da lib e não os reimplementam.
- **Versão fixada:** o `package.json` do frontend fixa a versão da lib. Atualizar é um passo deliberado, com os testes do frontend rodando.
- **Desenvolvimento local:** usar `npm link` ou workspace para testar a lib no sistema antes de publicar a versão.
- **Padrões da lib:** acessibilidade e textos em pt-BR desde a base.
- **Pendência:** a lib ainda está em construção. Antes de implementar o frontend, conferir o que ela já oferece e como é instalada.

## 7. Testes

- **TDD:** escrever o teste que falha, implementar o mínimo, refatorar. Não avançar com testes quebrando.
- **Padrão AAA** (Arrange, Act, Assert), com as três seções separadas visualmente.
- **Nomes explícitos**, mesmo que longos. Ex: `deveria_recusar_leitura_quando_paciente_pertence_a_outro_profissional`.
- Três tipos:
  - **Unitário:** pytest (backend) e Vitest (frontend). Dependências mockadas.
  - **Integração:** pytest com PostgreSQL real em container. Cobrir fronteiras entre camadas e o isolamento por RLS.
  - **E2E:** Playwright, nos fluxos críticos (login com 2FA, importar modelo, gerar e revisar laudo).
- Todo bug corrigido ganha teste de regressão **antes** do fix.
- Priorizar regras de negócio e pontos de integração. Não perseguir 100% de cobertura com testes triviais.
- **Obrigatório testar:** isolamento entre profissionais, pseudonimização antes da IA, e ausência de conteúdo sensível em logs.
- **Revisão de padrões:** ao terminar de aplicar cada spec, rodar `/revisar-spec` (script mecânico + agente revisor sobre o diff) antes do verify. Ele só sugere; as correções dependem de aprovação.

## 8. Qualidade e ferramentas

| Área | Ferramenta |
|---|---|
| Linter frontend | ESLint |
| Linter e formatação Python | Ruff |
| Tipagem Python | mypy |
| Migrações | Alembic |
| CI | GitHub Actions: lint, tipagem e testes a cada push, mais varredura de dependências e de segredos |

## 9. Fluxo de Git

- **Repositório:** monorepo privado no GitHub, com `backend/` e `frontend/`.
- **Branches:** `main` = produção, `dev` = desenvolvimento diário. Nunca commitar direto na `main`.
- **Merge** de `dev` para `main` ao fim do dia. Antes de cada merge, criar `backup/main-AAAA-MM-DD` a partir da `main` atual.
- **Commits:** Conventional Commits (`feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, `test:`), **em inglês**, objetivos, descrevendo o que mudou.
- **Tags:** SemVer anotadas (`git tag -a vX.Y.Z -m "..."`) em marcos estáveis, e sempre com push da tag.
- **Antes de commitar**, mostrar o diff ou resumo para confirmação.

### Comandos
Rodar tudo localmente com `docker compose up`. O `Makefile` expõe:
- `make test` — roda todos os testes
- `make lint` — roda os linters e a checagem de tipos
- `make migrate` — aplica as migrações do banco

## 10. Decisões pendentes

| Pendência | O que falta para decidir |
|---|---|
| Escopo de permissão do Google Drive | Avaliar o que cada escopo exige de verificação do app pelo Google e escolher o mínimo necessário |
| Editor interno | Escolher a biblioteca de texto rico e a forma de exportar Word e PDF mantendo o layout |
| Termos de uso, contrato de tratamento de dados e consentimento do paciente | Consultar advogado especialista em LGPD antes de vender |
| Repositório privado no GitHub | Criar e vincular a `D:\SaudIA` |
| Conclusão e publicação da `libPersonal` | Terminar a lib e definir como é instalada (npm/git) antes de iniciar o frontend |
| Provedor de IA padrão | Sugestão: Claude, com a abstração pronta para outros |
| Vínculo de registros entre profissionais da clínica | Só no futuro, e com consentimento explícito do paciente |

## 11. O que não fazer

- Não usar dado real de paciente em testes, exemplos, logs ou prompts de desenvolvimento.
- Não gravar conteúdo de laudos ou dados de pacientes em log.
- Não deixar o admin ou outro profissional acessar dados clínicos que não são seus.
- Não enviar dado identificável à IA sem pseudonimizar.
- Não acessar tabelas ou repositories de outro módulo.
- Não chamar um provedor de IA direto fora de `shared/ai`.
- Não deixar a IA decidir a qual paciente um arquivo pertence.
- Não emitir laudo sem revisão do profissional.
- Não commitar segredos, chaves de API ou `.env`.
- Não commitar direto na `main`.
- Não criar componente de UI no sistema: criar na `libPersonal` e importar.
- Não criar microserviços nem camadas "por precaução". Manter o que o tamanho do projeto exige.
- Não colocar dados reais de pacientes em servidor doméstico.
