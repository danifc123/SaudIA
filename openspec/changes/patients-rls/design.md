# Design

## Context

A Fase 1 entregou identidade: `get_current_user`, `require_roles` (que já exclui o admin de rotas clínicas), sessão de banco por requisição (`get_session`) e a migração `0002`. Hoje a aplicação conecta ao PostgreSQL com o mesmo usuário que cria as tabelas (no Docker e no CI, um superusuário), e nenhuma tabela tem RLS. Motivação e escopo estão em `proposal.md`; os requisitos, nas specs desta mudança.

Restrições do AGENTS.md que moldam o desenho: duas camadas de isolamento (RLS e filtro na aplicação); admin sem conteúdo clínico; módulos só se falam por services; services nunca fazem query direta; sem dado de paciente em log; testes só com dados fictícios; PostgreSQL real nos testes de integração, cobrindo o isolamento por RLS.

Fato técnico que dita o desenho: no PostgreSQL, superusuários e papéis com `BYPASSRLS` ignoram a RLS sempre, e o dono da tabela a ignora a menos que a tabela use `FORCE ROW LEVEL SECURITY`. Uma política correta, mas acessada por um superusuário, não protege nada.

## Goals / Non-Goals

**Goals:**
- Cadastro mínimo de pacientes, sempre de um único profissional, com a regra de homônimos.
- Isolamento real no banco: o PostgreSQL recusa dados de outro dono mesmo que a aplicação erre.
- Falha fechada: sem contexto do profissional, nenhuma linha é visível.
- Admin e contas suspensas fora das rotas de pacientes.

**Non-Goals:**
- Arquivos, Drive, laudos, templates, exportação e consentimento (outros módulos e fases).
- Criptografia por coluna e auditoria de acesso (ver Riscos).
- Frontend.

## Decisions

1. **A aplicação roda como `saudia_app`, via `SET LOCAL ROLE` a cada transação.**
   A migração `0003` cria o papel `saudia_app` (`NOLOGIN`, sem superusuário, sem `BYPASSRLS`), concede-o ao usuário da conexão e dá a ele os privilégios de dados (`SELECT/INSERT/UPDATE/DELETE`) nas tabelas existentes e, por `ALTER DEFAULT PRIVILEGES`, nas futuras. Um evento `after_begin` da fábrica de sessões executa `SET LOCAL ROLE saudia_app` em toda transação da aplicação, então nenhum caminho de código consegue esquecer o papel. As migrações (Alembic) usam o engine puro, como dono. Alternativa: um segundo usuário com login e senha próprios para a aplicação, que seria uma barreira ainda mais forte, mas exigiria uma segunda URL e a gestão de mais um segredo; fica como evolução para a VPS de produção, sem mudar as políticas. Trade-off aceito: quem controla a conexão do dono poderia emitir `RESET ROLE`; isso é risco de quem já tem o segredo do banco, não de um bug de requisição.

2. **Contexto do profissional por variável de transação.**
   `shared/rls.py` expõe uma função que guarda o identificador do profissional em `session.info` e o aplica com `set_config('app.current_user_id', <uuid>, true)` (válida só na transação). O mesmo evento `after_begin` reaplica o valor em cada nova transação da sessão (por exemplo, depois de um `commit` no meio da requisição), então o contexto não se perde. A função é chamada pela dependência de pacientes depois de `require_roles(Role.PROFISSIONAL)`, nunca por dado vindo do cliente. Sem a variável, `current_setting(..., true)` devolve vazio e a política não casa com nenhuma linha.

3. **Política única por dono, ativada e forçada.**
   Na tabela `patients`: `ENABLE ROW LEVEL SECURITY` e `FORCE ROW LEVEL SECURITY`, com a política `patients_owner_isolation` para todos os comandos, `USING` e `WITH CHECK` iguais a `owner_id = nullif(current_setting('app.current_user_id', true), '')::uuid`. `USING` esconde e protege linhas existentes; `WITH CHECK` impede inserir ou mover uma linha para outro dono. O `FORCE` mantém a regra mesmo se alguém acessar como dono não superusuário.

4. **Filtro por dono também na aplicação (segunda camada).**
   Todo método do repositório de pacientes recebe o `owner_id` e o aplica na consulta; o service o obtém do usuário autenticado, nunca do corpo da requisição. Paciente de outro dono responde 404 igual ao inexistente. As duas camadas são testadas separadamente: os testes de RLS fazem consultas sem filtro, e os testes do repositório provam o filtro com a RLS fora do caminho.

5. **`owner_id` é chave estrangeira para `users.id`.**
   Uma restrição de esquema garante que todo paciente tem um dono existente, `ON DELETE RESTRICT` (excluir um profissional com pacientes é decisão de fase futura, ligada a `compliance`). Não há consulta, join nem import entre módulos: o módulo `patients` nunca lê a tabela de `identity`. Alternativa: coluna sem FK, que evita qualquer acoplamento de esquema mas permite dono órfão; escolhemos integridade.

6. **Modelo e regra de homônimos.**
   `patients(id uuid, owner_id uuid, name, identification_number nullable, birth_date nullable, archived_at nullable, created_at, updated_at)`. O nome é normalizado na aplicação (espaços das pontas removidos e repetidos colapsados) e comparado sem diferenciar maiúsculas. A unicidade é um índice único em `(owner_id, lower(name), coalesce(identification_number, ''))`, que trata "sem número" como valor e vale entre ativos e arquivados. Violação vira 409. A data de nascimento não pode estar no futuro (relógio injetável, como na Fase 1).

7. **Arquivar e excluir.**
   Arquivar grava `archived_at` (e desarquivar o limpa). A exclusão definitiva (`DELETE`) só é aceita para paciente arquivado (409 caso contrário) e remove a linha. Sem `compliance` ainda, não há outras tabelas com dados do paciente para apagar junto; quando existirem, a exclusão passará por um service que as coordena.

8. **API REST e schemas.**
   `GET/POST /api/v1/patients`, `GET/PATCH /api/v1/patients/{id}`, `POST /api/v1/patients/{id}/archive` e `/unarchive`, `DELETE /api/v1/patients/{id}`. Listagem com `q` (contém, sem diferenciar maiúsculas, com escape de `%` e `_`), `include_archived`, `limit` (padrão 50, máximo 200) e `offset`, ordenada por nome. Schemas de entrada rejeitam campos extras (`extra="forbid"`), o que recusa CPF, `owner_id` e qualquer campo fora do cadastro mínimo; a resposta nunca traz `owner_id`. Todas as rotas dependem de `require_roles(Role.PROFISSIONAL)`; a varredura de rotas protegidas da Fase 1 continua valendo.

9. **Nada de paciente em log.**
   O log de acesso já não grava corpo nem query string (o termo de busca vai na query). Os services de pacientes não logam nome, data ou número. Eventos técnicos (criação, arquivamento, exclusão) podem ir ao logger `saudia.security` apenas com o identificador do paciente e do profissional; a trilha formal de acesso é do `compliance`.

10. **Estratégia de testes.**
    Unitários para validação do nome, normalização, data futura e regras do service com repositório falso. Integração com PostgreSQL real, sempre como `saudia_app` (a conexão de teste é de superusuário, então a fixture aplica `SET LOCAL ROLE` e o contexto exatamente como a aplicação): consultas sem filtro como profissional A, inserção com dono B, alteração e exclusão em massa, ausência de contexto, `SET row_security = off`, e o papel efetivo da fábrica de sessões. HTTP ponta a ponta com dois profissionais e um admin. Nomes de teste explícitos, padrão AAA, dados fictícios (e-mails em `exemplo.test`, nomes como "Maria Fictícia").

11. **Migração e ambientes.**
    `0003` cria o papel de forma idempotente (`DO` com verificação em `pg_roles`), a tabela, os índices, a RLS, a política e os privilégios; o `downgrade` remove política e tabela e retira os privilégios e o papel. O papel é por banco (`NOLOGIN`, sem senha, então não há segredo novo). No CI e no Docker local o usuário do banco já pode criar papéis; em nuvem gerenciada, o usuário das migrações precisa dessa permissão, a registrar antes do deploy.

## Risks / Trade-offs

- **Quem tem o segredo do dono do banco pode sair do papel** → fora do modelo de ameaça da requisição; reforço futuro com login separado para a aplicação (decisão 1) e disco criptografado no servidor.
- **Esquecer o contexto em uma rota nova** → falha fechada (zero linhas, escrita recusada); teste de varredura garante que rotas de paciente usam a dependência de contexto.
- **Dado em repouso sem criptografia por coluna** → proteção por disco criptografado e backup no servidor (regra do AGENTS.md para dados reais); criptografia por coluna avaliada se o piloto exigir.
- **Desempenho da política** → comparação indexada por `owner_id` (índice composto da regra de homônimos); aceitável no volume do piloto.
- **Exclusão definitiva sem trilha de auditoria** → registrada só como evento técnico; a auditoria formal e a exportação dependem do `compliance`.
- **Dono de paciente fixo** → trocar o dono não é permitido; se a clínica precisar transferir pacientes, será uma mudança própria com consentimento.
- **Testes em contêiner como superusuário** → mitigado por fixture que assume o papel da aplicação; um teste prova que a fábrica de sessões realmente usa `saudia_app`.

## Migration Plan

Aplicar a migração `0003` (`make migrate`) com o usuário dono. Depois dela, a aplicação passa a operar como `saudia_app` em todas as transações, inclusive nas rotas de identidade; os testes existentes de identidade devem continuar verdes. Rollback: reverter a migração (`downgrade`) e o código; não existem dados de paciente reais ainda.

## Open Questions

- Limite de tamanho do nome e do número de identificação (sugestão: 200 e 20 caracteres), ajustável sem mudar as specs.
- Na fase de `compliance`, definir se a exclusão definitiva também apaga eventos de auditoria do paciente ou os anonimiza.
