# Tasks

## 1. libPersonal: componente Pagination (repositório `d:\libPersonal`)

- [x] 1.1 Escrever os testes do `Pagination` (página atual, anterior/próxima, desabilitar na primeira página e sem próxima, callback, rótulos pt-BR, `nav` rotulada e `aria-current`) e verificar que falham
- [x] 1.2 Implementar o `Pagination` com `page`, `onPageChange`, `hasNext` e rótulos configuráveis, e exportá-lo; verificar que os testes passam
- [x] 1.3 Rodar `npm run lint`, `npm run typecheck`, `npm test` e `npm run build` na lib e verificar tudo verde com o `dist/` reconstruído
- [x] 1.4 Com autorização do Daniel: commitar na `dev`, criar a tag anotada `v0.8.0` e enviar `dev` e a tag; verificar com `git ls-remote --tags` que `v0.8.0` existe

## 2. Backend: respostas de pacientes sem cache

- [x] 2.1 Escrever testes de integração que exigem `Cache-Control: no-store` na listagem, na consulta, na criação e em respostas de erro (404, 409) de `/api/v1/patients`, e verificar que falham
- [x] 2.2 Aplicar o cabeçalho no router de pacientes e verificar que os testes passam e `pytest`, `ruff` e `mypy` seguem sem novos erros nos arquivos do módulo

## 3. Frontend: base de dados e sessão

- [x] 3.1 Com autorização: instalar `@tanstack/react-query` com versão exata e atualizar `libpersonal-ui` para `v0.8.0`; verificar `npm ls` e que `npm run build` continua passando
- [x] 3.2 Escrever testes do descarte de cache (cache vazio ao logout, ao 401/403 da renovação, e preservado quando só o token é renovado) e verificar que falham
- [x] 3.3 Criar o `QueryClient` único em `src/shared/query/`, o `QueryClientProvider` em `app/providers.tsx` e o assinante do `session-store` que chama `clear()`; verificar que os testes passam e os testes de logout e de sessão existentes seguem verdes
- [x] 3.4 Escrever o teste do `useDebouncedValue` (300 ms, só o último valor, limpeza ao desmontar) com timers falsos e verificar que falha, depois implementá-lo e verificar que passa

## 4. Frontend: acesso de dados de pacientes

- [x] 4.1 Escrever testes da camada `features/patients/api.ts` (listar com `q`, `include_archived`, `limit`/`offset`; consultar; criar; editar; arquivar; desarquivar; excluir; propagação de `ApiError`) com `fetch` simulado e nomes fictícios, e verificar que falham
- [x] 4.2 Implementar `api.ts`, as chaves de consulta e os hooks `usePatientList`, `usePatient` e as mutações com invalidação de `['patients']`; verificar que os testes passam
- [x] 4.3 Escrever e fazer passar os testes de paginação por `limit+1` (50 exibidos, `hasNext` só com 51 recebidos) e da visão "Arquivados" (somente arquivados exibidos)

## 5. Frontend: telas

- [x] 5.1 Escrever testes da lista (tabela, vazio, erro com "tentar de novo", carregando, busca com atraso fora da URL, alternador Ativos/Arquivados, volta à página 1) e verificar que falham
- [x] 5.2 Implementar a página de lista com `Table`, `Segmented`, campo de busca, `Pagination`, `EmptyState` e `Skeleton`; verificar que os testes passam
- [x] 5.3 Escrever testes do `PatientForm` e das páginas de cadastro e edição (validação de nome e data futura, 409 orienta número, 422 mostra o motivo mantendo os dados, 404 "não encontrado", sucesso volta à lista com aviso sem nome) e verificar que falham
- [x] 5.4 Implementar `PatientForm`, página de cadastro e página de edição; verificar que os testes passam
- [x] 5.5 Escrever testes de arquivar/desarquivar e de exclusão (só para arquivado, confirmação com aviso sobre laudos, cancelar não envia requisição) e verificar que falham; implementar a ação e o `DeletePatientDialog` e verificar que passam
- [x] 5.6 Escrever o teste de privacidade (avisos sem nome, título da aba sem nome, `localStorage`/`sessionStorage` vazios, nenhum `console.*` chamado) e verificar que passa com as telas prontas

## 6. Frontend: rotas e menu

- [x] 6.1 Escrever testes de rota (profissional vê o menu "Pacientes"; admin não vê e recebe "acesso negado"; sem sessão vai ao login e volta a `/pacientes`) e verificar que falham
- [x] 6.2 Criar `features/patients/routes.tsx` com `RequireRole`, agregá-lo em `app/routes.tsx` e filtrar os itens do menu por papel em `authenticated-layout.tsx`; verificar que os testes passam

## 7. Integração e fechamento

- [x] 7.1 Rodar `npm run lint`, `npm test` e `npm run build` no frontend e `make lint`/`make test` no backend; verificar tudo verde
- [x] 7.2 Verificação manual no navegador com Docker, backend e Vite locais e dados fictícios: login do profissional, cadastrar, buscar, editar, arquivar, excluir e checar o cabeçalho `no-store`, o armazenamento vazio e o cache limpo após sair; verificar que o admin vê "acesso negado"
- [x] 7.3 Registrar a nota da fase em `NOTAS-ATUALIZACAO-README.md` (fora do git) e rodar `openspec validate frontend-patients --type change --strict`

## Workflow follow-up

- Rodar `/revisar-spec` antes do verify; correções só com aprovação.
- Rodar o verify e, depois, arquivar a mudança.
- Atualizar o README somente quando o Daniel avisar que é fim do dia.
