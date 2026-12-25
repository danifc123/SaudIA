# Tasks

## 1. libPersonal: componente QrCode (repositório `d:\libPersonal`, branch `dev`)

- [x] 1.1 Conferir como a lib organiza componentes, testes, exportações, playground e docs, e escolher o gerador de QR (tamanho, licença, sem dependências), registrando a escolha no `design.md`
- [x] 1.2 Teste que falha: `QrCode` desenha um SVG com `role="img"` e o rótulo informado; mesmo texto gera o mesmo desenho; sem requisição de rede
- [x] 1.3 Teste que falha: texto vazio ou longo demais mostra mensagem de erro acessível, sem lançar exceção
- [x] 1.4 Implementar `QrCode` (props `value`, `size`, `label`, nível de correção `M`) e exportá-lo em `src/react/index.ts`
- [x] 1.5 Estilo: módulos escuros sobre fundo claro nos dois temas, com contraste suficiente para leitura por câmera; entrada no playground e nos docs

## 2. libPersonal: componente CodeInput

- [x] 2.1 Teste que falha: digitar 6 números preenche o valor e chama `onComplete` uma vez com o valor
- [x] 2.2 Teste que falha: colar "123 456" ou "123456" deixa `123456`; letras e símbolos não entram
- [x] 2.3 Teste que falha: dentro de um `Field`, rótulo, descrição e erro ficam ligados ao campo; atributos `inputMode="numeric"`, `autocomplete="one-time-code"` e `maxLength`
- [x] 2.4 Implementar `CodeInput` (tamanho configurável, padrão 6, foco automático opcional) e exportá-lo; entrada no playground e nos docs

## 3. libPersonal: publicação (confirmar com o Daniel antes de commitar e de criar a tag)

- [x] 3.1 Rodar `npm run lint`, `typecheck`, `test` e `build` (o `dist/` é versionado) e mostrar o resumo do diff da lib
- [x] 3.2 Commitar na `dev` da lib e criar a tag anotada `v0.7.0` (com o push da tag só mediante confirmação)

## 4. Base do frontend do SaudIA

- [x] 4.1 Teste que falha: `package.json` fixa a `libPersonal` em tag exata; instalar a lib (por `npm link` até a tag existir, depois `github:danifc123/libPersonal#v0.7.0`) e importar os estilos e o tema na entrada da aplicação
- [x] 4.2 Configurar o proxy do Vite para `/api` com `VITE_API_TARGET` e conferir que o build não embute endereço do backend nem segredo
- [x] 4.3 Teste que falha e implementação do roteador (`react-router`): estrutura `src/app/`, `src/shared/`, `src/features/`; página "não encontrado" em pt-BR
- [x] 4.4 Manter o título "SaudIA" e o idioma `pt-BR` testados e ajustar `App.test.tsx` ao roteador

## 5. Sessão e cliente HTTP (`src/shared/`)

- [x] 5.1 Teste que falha: o store de sessão guarda o access token só em memória, expõe papel (claim `role`) e notifica mudanças; token malformado equivale a sem sessão; nada vai a `localStorage` nem `sessionStorage`
- [x] 5.2 Implementar o store de sessão e o hook para o React
- [x] 5.3 Teste que falha: o cliente injeta o `Authorization`, converte erro em `ApiError` com o `detail` e sem eco do corpo enviado
- [x] 5.4 Teste que falha: ao receber 401 o cliente renova uma vez e repete a requisição; várias requisições simultâneas fazem uma única chamada de refresh; refresh que falha encerra a sessão; `/auth/*` não passa pela renovação
- [x] 5.5 Implementar o cliente (`request`) com a renovação single-flight
- [x] 5.6 Teste que falha e implementação da recuperação da sessão ao carregar a página (`POST /auth/refresh`), com estado de "carregando" e redirecionamento ao login quando não há sessão

## 6. Feature de acesso (`src/features/auth/`)

- [x] 6.1 Teste que falha e implementação de `api.ts`: chamadas tipadas de `/auth/login`, `/password/change-required`, `/2fa/enroll`, `/2fa/confirm`, `/login/2fa` e `/logout`
- [x] 6.2 Teste que falha: o hook do fluxo leva cada `status` do login à etapa certa, guarda o token temporário só no estado, e o descarta ao concluir ou ao receber 401 (volta ao login com a mensagem de reinício)
- [x] 6.3 Teste que falha e implementação da tela de login: credenciais inválidas mostram "Credenciais inválidas" sem distinguir e-mail de senha; campos com `autocomplete` correto
- [x] 6.4 Teste que falha e implementação da troca de senha: confirmação diferente bloqueia o envio; 422 mostra o motivo recebido
- [x] 6.5 Teste que falha e implementação do cadastro do 2FA: QR e segredo em texto, `CodeInput`, "Código inválido", sessão aberta ao confirmar
- [x] 6.6 Teste que falha e implementação do painel de códigos de recuperação: exibição única, copiar, caixa "Guardei os códigos" habilitando "Continuar"; segredo, URI e códigos anulados ao sair da etapa
- [x] 6.7 Teste que falha e implementação da verificação do 2FA: código do aplicativo, alternativa de código de recuperação, 429 informa bloqueio sem reenviar sozinho
- [x] 6.8 Teste que falha: o fluxo completo de login, cadastro do 2FA e logout não grava em `localStorage`/`sessionStorage` e não manda senha, código, segredo, URI nem token ao `console`

## 7. Casca autenticada e proteção por papel

- [x] 7.1 Teste que falha e implementação do guard `RequireRole`: sem sessão vai ao login e volta à rota pedida; papel insuficiente mostra "acesso negado" sem carregar a área; 403 do backend vira "acesso negado"
- [x] 7.2 Teste que falha e implementação da casca com `AppShell`, `Sidebar` e `Topbar` da lib: saudação neutra (sem nome de paciente), menu vazio por ora e botão "Sair"
- [x] 7.3 Teste que falha e implementação do logout: chama `/auth/logout`, descarta o token da memória e volta ao login mesmo se a chamada falhar

## 8. Verificação final

- [x] 8.1 Rodar `npm run lint`, `npm test` e `npm run build` no frontend e conferir que o bundle não traz segredo nem endereço do backend
- [x] 8.2 Verificação manual com backend e banco no Docker: login com um usuário fictício criado pela CLI, cadastro do 2FA, recarregar a página, expirar o token, logout
- [x] 8.3 Registrar a nota do dia em `NOTAS-ATUALIZACAO-README.md` (fora do git): nova tag da lib, frontend com login e 2FA, como rodar, aviso do `npm link` e credencial do GitHub para o CI
