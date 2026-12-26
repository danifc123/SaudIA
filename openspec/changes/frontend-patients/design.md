# Design

## Context

Motivação e escopo em `proposal.md`; requisitos nos specs. Estado atual relevante:

- O frontend tem login, sessão só em memória (`shared/session/session-store.ts`), cliente HTTP `request<T>()` com renovação única do token (`shared/api/client.ts`), casca autenticada com `Sidebar groups={[]}` e `RequireRole`, ainda sem uso real.
- A API `/api/v1/patients` é só do profissional (admin recebe 403). A lista devolve um **array simples, sem total** (`q`, `include_archived`, `limit` 1–200, `offset`). Homônimo devolve 409, validação 422, paciente de outro dono 404. Excluir exige paciente arquivado e apaga os laudos dele (FK em cascata).
- A `libPersonal` (v0.7.0) tem `Table`, `Modal`, `Toast`, `Badge`, `Segmented`, `Skeleton`, `EmptyState`, `Form/Field/Input`, mas não tem `Pagination`. Não há date picker; usa-se `Input type="date"`.
- Regras do AGENTS.md: componente de UI genérico só na lib; telas e composições do SaudIA ficam no sistema; nenhum dado de paciente em log, URL ou armazenamento.

## Goals / Non-Goals

**Goals:**
- Primeira feature real do frontend, seguindo `src/features/<feature>/` e o padrão das telas de auth (hook de estado + componentes pequenos + `routes.tsx` da feature).
- Camada de dados com cache em memória, invalidação após mutações e descarte total no fim da sessão.
- Dar à lib um `Pagination` reutilizável pelas próximas listas (arquivos, laudos).

**Non-Goals:**
- Total de registros, ordenação escolhida pelo usuário, busca por outros campos, seleção em lote.
- Mudar contrato JSON do backend (só o cabeçalho `Cache-Control`).
- Persistir cache entre recargas (sem `persist`/armazenamento).

## Decisions

**1. TanStack Query para dados do servidor** (`@tanstack/react-query`, v5). `useQuery` para lista e detalhe, `useMutation` para criar/editar/arquivar/desarquivar/excluir, com `invalidateQueries({ queryKey: ['patients'] })` no sucesso. A lista usa `placeholderData: keepPreviousData` para a tabela não piscar ao trocar de página ou de busca. *Alternativas:* `useEffect` + `useState` à mão (já mostrou custo em `use-login-flow`: corridas e respostas atrasadas, que o Query resolve por chave de consulta) e SWR (menos recursos de mutação). O cliente `request()` continua sendo o único acesso HTTP; o Query só orquestra.

**2. Um único `QueryClient`, em `src/shared/query/`, limpo com a sessão.** O cliente é criado uma vez e entregue por `QueryClientProvider` em `app/providers.tsx`. Um assinante do `session-store` chama `queryClient.clear()` quando o token passa de existente para ausente (logout, renovação recusada), o que cobre os dois caminhos do spec sem espalhar chamadas. `clear()` esvazia consultas e mutações e cancela consultas em andamento. Opções padrão: `retry: false` para 4xx (erros de negócio não se repetem), `staleTime` curto (30 s) e `gcTime` padrão, sem persistência. *Alternativa:* limpar dentro de `logout()`; descartada porque a expiração da sessão não passa por ele.

**3. Chaves e limites de consulta.** Chave `['patients','list',{ q, archived, page }]` e `['patients','detail', id]`. Para saber se há próxima página sem total, a tela pede `limit=51` e exibe 50 (`limit+1`); `Pagination` recebe `hasNext`. A visão "Arquivados" reaproveita `include_archived=true` e filtra por `archived_at` no cliente apenas para esconder ativos, porque a API não tem "somente arquivados"; isso limita a página útil ao que vier do servidor. *Ressalva registrada em Riscos.*

**4. Busca com atraso, fora da URL.** Um hook `useDebouncedValue` (300 ms) alimenta a chave da consulta; o texto fica em `useState` na tela. Fora da URL para não entrar em histórico, `Referer` nem logs de proxy; o preço é perder link compartilhável da busca (aceitável: os dados são pessoais). Trocar busca ou visão reinicia `page` em 1.

**5. Rotas e acesso.** `features/patients/routes.tsx` exporta `patientRoutes` (`/pacientes`, `/pacientes/novo`, `/pacientes/:id`); `app/routes.tsx` as agrega, como já faz com `authRoutes`, sob `<RequireRole roles={['profissional']} />` (a guarda é da casca, então a feature não importa de `app/`). O item de menu vem de uma lista de itens por papel em `app/navigation.ts`, filtrada por `useRole()` em `authenticated-layout.tsx` (`Sidebar groups`). A UI só decide o que exibir; a segurança continua no backend.

**6. Formulário único para cadastro e edição.** `PatientForm` (composição do SaudIA com `Form/Field/Input/Button` da lib) recebe valores iniciais e um `onSubmit`. Valida o nome em branco e a data futura antes de enviar; mapeia `ApiError` 409 → mensagem sobre número de identificação e 422 → motivo no formulário, sem apagar o digitado. `ApiError.detail` do backend não contém dado de paciente (mensagens fixas), então pode ser exibido.

**7. Confirmação de exclusão composta no SaudIA.** `DeletePatientDialog` monta o `Modal` da lib (título, texto de aviso sobre laudos, "Cancelar"/"Excluir"). Não vira componente genérico da lib porque o conteúdo é específico do domínio; se um segundo uso surgir, extrai-se para a lib. A ação "excluir" só renderiza para paciente arquivado.

**8. `Pagination` na lib.** Props: `page`, `onPageChange`, `hasNext` (e opcional `pageCount` quando houver total), rótulos pt-BR configuráveis; `nav` rotulada com `aria-current` na página atual. Criado com TDD na `libPersonal`, `npm run build` antes do commit, tag `v0.8.0`. O SaudIA só atualiza a versão fixada depois da tag.

**9. `Cache-Control: no-store` no backend.** Middleware restrito ao prefixo `/api/v1/patients` (`app/no_store.py`), porque um cabeçalho posto na rota não alcança as respostas de erro (`HTTPException`, 401 do JWT). Testes de integração cobrem listagem, criação, consulta, 404, 409 e 401, e que `/health` não muda.

**10. Privacidade na camada de UI.** Toasts usam textos fixos por ação. O título da aba não muda por paciente. Nenhum `console.*` na feature. Testes usam só nomes fictícios e verificam `localStorage`/`sessionStorage` vazios e URL sem a busca.

## Risks / Trade-offs

- **"Arquivados" sem filtro no servidor** → a API só tem `include_archived`, que mistura ativos e arquivados; filtrar no cliente pode deixar páginas quase vazias. Mitigação: pedir `limit=51` e aceitar o custo no piloto; se incomodar, abrir uma mudança pequena no backend (`archived=only`) em vez de contornar no cliente.
- **Cache com dado pessoal na memória do navegador** → limpo no logout e na expiração, `no-store` nas respostas, sem persistência. Risco residual: aba aberta sem sair (mesmo risco da sessão).
- **Nova dependência** (`@tanstack/react-query`) → instalação só com autorização, versão fixada; superfície pequena e amplamente usada.
- **Lib em outro repositório** → ordem obrigatória lib → tag → SaudIA; testar antes com `npm link`. Sem a tag, o SaudIA não avança.
- **Busca fora da URL** → recarregar a página perde o filtro; aceito pela privacidade.
- **Excluir apaga laudos** → mitigado pelo texto explícito na confirmação e pela exigência de arquivar antes (backend).

## Migration Plan

1. `Pagination` na lib, tag `v0.8.0` (push com autorização).
2. Backend: cabeçalho `no-store` com teste.
3. Frontend: dependência, provider e limpeza de cache, feature, rotas e menu.
4. Sem migração de banco nem mudança de contrato; reverter é remover as rotas e voltar a versão da lib.
