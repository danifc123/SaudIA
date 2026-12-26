# Proposal

## Why

O backend já permite cadastrar, listar, editar, arquivar e excluir pacientes (`patient-records`), mas o profissional ainda não tem nenhuma tela para isso: depois do login ele cai numa página de boas-vindas com o menu vazio. Sem pacientes na tela não há como associar arquivos do Drive nem emitir laudos, que são as próximas fases. Esta fase entrega a primeira funcionalidade real do frontend, sobre a casca autenticada da `frontend-foundation`.

## What Changes

- Novas telas do profissional, em `src/features/patients/`: lista de pacientes em `/pacientes`, cadastro em `/pacientes/novo` e edição em `/pacientes/:id`.
- Lista com busca por nome feita no servidor (atraso de ~300 ms, texto guardado no estado do componente e **não** na URL), alternador **Ativos / Arquivados**, tabela (nome, número de identificação, nascimento, situação) e paginação de 50 em 50.
- Cadastro e edição com nome, número de identificação (opcional) e data de nascimento (opcional); erro 409 de homônimo orienta a informar o número de identificação; erros 422 aparecem no campo.
- Arquivar e desarquivar a partir da edição e da lista; **excluir definitivamente só na visão Arquivados**, com confirmação que avisa que os laudos do paciente também serão apagados.
- Menu lateral "Pacientes" visível só para o papel `profissional` (primeiro uso real do `RequireRole`); o admin que abrir `/pacientes` vê "acesso negado".
- Dados do servidor passam a ser buscados com **TanStack Query** (`@tanstack/react-query`), com o cache inteiramente limpo no logout e quando a sessão é encerrada.
- Novo componente `Pagination` na `libPersonal`, publicado na tag `v0.8.0`; o SaudIA atualiza a versão fixada só depois da tag existir.
- Backend (pequeno): respostas de `/api/v1/patients` passam a enviar `Cache-Control: no-store`, como já fazem exportação e templates.
- Avisos (toast) e títulos de aba nunca incluem o nome do paciente; nada de paciente vai ao console, à URL ou ao armazenamento do navegador.

Fora de escopo: associação de arquivos do Drive a pacientes, qualquer tela de laudos, testes E2E com Playwright, painel do admin, busca por número de identificação ou por data, ordenação escolhida pelo usuário, importação em lote.

## Capabilities

### New Capabilities
- `frontend-patients`: telas de lista, busca, paginação, cadastro, edição, arquivamento e exclusão de pacientes do profissional, com o tratamento de erros, a privacidade no navegador e o acesso por papel.

### Modified Capabilities
- `ui-library-components`: passa a exigir o componente `Pagination` na `libPersonal` e sua publicação na tag `v0.8.0`.
- `patient-records`: as respostas da API de pacientes passam a proibir cache (`Cache-Control: no-store`).
- `frontend-auth`: o logout e o fim da sessão passam a descartar também o cache de dados do servidor.

## Impact

- **Frontend** (`d:\SaudIA\frontend`): nova feature `patients`, rotas e item de menu, `QueryClientProvider` em `app/providers.tsx`, limpeza do cache no logout/sessão expirada. Nova dependência `@tanstack/react-query` (instalação só com autorização) e `libpersonal-ui` atualizada de `v0.7.0` para `v0.8.0`.
- **libPersonal** (`d:\libPersonal`, outro repositório): componente `Pagination` com testes, commit, `dist/` reconstruído e tag `v0.8.0`; push só com autorização.
- **Backend** (módulo `patients`): apenas o cabeçalho `Cache-Control` nas respostas do router; sem mudança de modelo, migração ou contrato JSON.
- **Módulos afetados:** `patients` (cabeçalho), `identity` não muda (o frontend só consome os endpoints existentes).
- **LGPD / privacidade:** a tela exibe dado pessoal (nome, número, nascimento) de saúde. Mitigações: dados só em memória (cache do Query, esvaziado no logout), `no-store` nas respostas, nenhum nome em toast, título de aba, URL, console ou armazenamento, busca fora da URL (evita histórico e logs de proxy), o isolamento entre profissionais continua sendo garantido só pelo backend (RLS + filtro) e o admin não acessa a área. Testes usam apenas nomes fictícios.
