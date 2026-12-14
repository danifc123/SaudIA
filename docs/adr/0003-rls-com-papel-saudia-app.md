# ADR 0003: Isolamento por RLS com o papel `saudia_app`

- **Status:** Aceita. Change `patients-rls`, aplicada às demais tabelas com dono.
- **Evidência:** `openspec/changes/archive/2026-12-13-patients-rls/design.md` (decisões 1 a 5); `backend/app/shared/rls.py`; `backend/app/database.py`; migrations `0003` a `0006`.

## Contexto

Dado de saúde é sensível e cada profissional só pode ver os seus registros, inclusive do admin. O `AGENTS.md` exige duas camadas de isolamento: Row-Level Security e filtro na aplicação. No PostgreSQL, superusuários e papéis com `BYPASSRLS` ignoram a RLS, e o dono da tabela também, a menos que se use `FORCE ROW LEVEL SECURITY`. Uma política correta acessada por um superusuário não protege nada.

## Decisão

- A migration `0003` cria o papel `saudia_app` (`NOLOGIN`, sem superusuário e sem `BYPASSRLS`) com privilégios de dados.
- Um evento `after_begin` da fábrica de sessões executa `SET LOCAL ROLE saudia_app`; assim nenhum caminho esquece o papel. As migrations rodam como dono, com o engine puro.
- O profissional logado vai numa variável de transação (`app.current_user_id`, via `bind_current_user`). Sem ela, a política não casa nenhuma linha (falha fechada).
- Cada tabela com `owner_id` tem `ENABLE` e `FORCE ROW LEVEL SECURITY` e a política `<tabela>_owner_isolation` com `USING` e `WITH CHECK`.
- Os repositories também filtram por `owner_id` (segunda camada). O worker usa `claim_next_job` e executa cada tarefa numa sessão ligada ao dono.

## Consequências

- O banco recusa dados de outro dono mesmo que a aplicação erre.
- Esquecer o contexto numa rota nova resulta em zero linhas, não em vazamento.
- Quem controla a conexão do dono do banco pode emitir `RESET ROLE`. O design aponta como evolução um login de banco separado para a aplicação na VPS, sem mudar as políticas.
- O papel é criado por banco e exige que o usuário das migrations possa criar papéis (a registrar antes de um deploy em nuvem gerenciada).
- Os testes de integração precisam assumir o papel da aplicação para provar a RLS (superusuário de teste a ignoraria).
