# Tasks

## 1. libPersonal: componente FileInput (repositório `d:\libPersonal`)

- [ ] 1.1 Escrever os testes do `FileInput` (escolher arquivo e callback, mostrar nome e tamanho, remover, `accept`, `disabled`, rótulos pt-BR configuráveis, integração com `Field` para erro e `aria-invalid`, uso só pelo teclado e nome acessível) e verificar que falham
- [ ] 1.2 Implementar o `FileInput` com `file`, `onChange`, `accept` e rótulos configuráveis, estilos e exportação; verificar que os testes passam
- [ ] 1.3 Rodar `npm run lint`, `npm run typecheck`, `npm test` e `npm run build` na lib e verificar tudo verde com o `dist/` reconstruído
- [ ] 1.4 Com autorização do Daniel: commitar na `dev`, criar a tag anotada `v0.9.0` e enviar `dev` e a tag; verificar com `git ls-remote --tags` que `v0.9.0` existe

## 2. Backend: respostas de modelos e da credencial sem cache

- [ ] 2.1 Escrever testes de integração que exigem `Cache-Control: no-store` na listagem, no detalhe e nos erros (401, 404, 409, 422) de `/api/v1/templates` e de `/api/v1/ai-credential`, e que `/health` e um caminho apenas parecido com o prefixo não mudam; verificar que falham
- [ ] 2.2 Registrar os dois prefixos em `register_no_store` e verificar que os testes passam e `pytest`, `ruff` e `mypy` seguem sem novos erros

## 3. Frontend: cliente HTTP e dependência

- [ ] 3.1 Com autorização: atualizar `libpersonal-ui` para `v0.9.0` (versão exata); verificar `npm ls` e que `npm run build` passa
- [ ] 3.2 Escrever testes do `request()` com `FormData` (sem `Content-Type` manual, corpo não serializado, repetição após renovação do token reenvia o mesmo corpo) e do `requestFile()` (devolve o `Blob`, propaga `ApiError`); verificar que falham
- [ ] 3.3 Implementar o suporte a `FormData` e o `requestFile()` em `shared/api/client.ts`; verificar que os testes passam e os de auth e pacientes seguem verdes

## 4. Frontend: credencial de IA

- [ ] 4.1 Escrever testes da camada `features/ai-credential/api.ts` (consultar com 404 sem credencial, salvar, testar, remover) com `fetch` simulado e dados fictícios, e verificar que falham; implementar a camada e os hooks com invalidação
- [ ] 4.2 Escrever testes da tela `/configuracoes/ia` (formulário vazio sem credencial; chave mascarada e campo da chave vazio com credencial; validação de provedor, modelo e chave; 422 mantém os dados; chave esvaziada ao salvar; teste com sucesso e com falha por código; remover com confirmação e cancelamento) e verificar que falham
- [ ] 4.3 Implementar a tela, o mapa fixo de mensagens por código de erro e o diálogo de remoção; verificar que os testes passam
- [ ] 4.4 Escrever o teste de privacidade da credencial (chave fictícia fora de `localStorage`, `sessionStorage`, URL, aviso, título e console) e verificar que passa

## 5. Frontend: modelos, lista e importação

- [ ] 5.1 Escrever testes da camada `features/templates/api.ts` (listar, consultar, importar com `FormData`, editar, confirmar, reimportar, baixar original, apagar original, excluir) e dos hooks, incluindo `refetchInterval` que só vale em "importando"; verificar que falham, implementar e verificar que passam
- [ ] 5.2 Escrever testes da lista `/modelos` (tabela com estado em pt-BR, vazio com ação de importar, erro com tentar de novo, carregando, reimportar, excluir com confirmação) e verificar que falham; implementar e verificar que passam
- [ ] 5.3 Escrever testes da importação `/modelos/importar` (declaração obrigatória, tipo e 10 MB no cliente, 409 sem credencial com link para `/configuracoes/ia`, 409 nome repetido, 422, sucesso leva ao modelo "importando") e verificar que falham; implementar e verificar que passam

## 6. Frontend: acompanhamento e revisão

- [ ] 6.1 Escrever testes do acompanhamento (consulta periódica em "importando", para em "em revisão" e "falhou", mensagem fixa por código, reimportar, original apagado orienta enviar de novo, 404 "modelo não encontrado") e verificar que falham; implementar e verificar que passam
- [ ] 6.2 Escrever testes das funções puras de edição da estrutura (alternar fixo/variável, valor e instrução, texto do bloco) e do teste de regressão que garante que blocos, estilos, página e campos desconhecidos seguem idênticos (estruturas v1 e v2 com tabela, linha e imagem); verificar que falham, implementar e verificar que passam
- [ ] 6.3 Escrever testes da tela de revisão (lista de campos com alternância e erro no campo, texto dos blocos de título e texto com marcadores destacados, demais blocos só em resumo, `PATCH` com o `content` inteiro, 422 mantém o digitado, aviso antes de salvar modelo confirmado, confirmar, "Ver original" por `Blob` com URL revogada, excluir original e modelo com confirmação) e verificar que falham; implementar e verificar que passam
- [ ] 6.4 Escrever o teste de privacidade dos modelos (avisos sem nome de modelo ou arquivo, título da aba, `localStorage`/`sessionStorage` vazios, nenhum `console.*`, URL só com o identificador) e verificar que passa

## 7. Frontend: rotas e menu

- [ ] 7.1 Escrever testes de rota (profissional vê "Modelos" e "Credencial de IA"; admin não vê e recebe "acesso negado" nas quatro rotas; sem sessão vai ao login e volta) e verificar que falham
- [ ] 7.2 Criar `features/templates/routes.tsx` e `features/ai-credential/routes.tsx`, agregá-los em `app/routes.tsx` sob `RequireRole` e acrescentar os itens em `app/navigation.ts`; verificar que os testes passam

## 8. Verificação final

- [ ] 8.1 Rodar `npm run lint`, `npm test` e `npm run build` no frontend e `pytest`, `ruff` e `mypy` no backend; verificar tudo verde
- [ ] 8.2 Com o backend e o Vite no ar, verificar no navegador (dados fictícios): cadastrar credencial, importar um PDF fictício, ver o acompanhamento, alternar um campo, editar um texto, confirmar e excluir; checar `localStorage` e `sessionStorage` vazios e `cache-control: no-store` pelo proxy
- [ ] 8.3 Registrar em `NOTAS-ATUALIZACAO-README.md` o que mudou e o que ficou de fora (sem alterar o README)
