# Design

## Context

- O `frontend/` é o esqueleto do Vite (React 19, TypeScript, Vitest, ESLint) com uma página em branco. Não há roteador, cliente HTTP, `libPersonal` nem proxy.
- O backend já fixa o contrato de sessão: `POST /auth/login` devolve só `status` e `challenge_token`; o access token (15 min) vem no corpo de `/login/2fa`, `/2fa/confirm` e `/refresh`; o refresh token (7 dias) vai em cookie `HttpOnly`, `SameSite=Strict`, restrito a `/api/v1/auth`, `Secure` em produção. Não há CORS. O JWT leva as claims `sub` e `role`.
- A `libPersonal` está na `v0.6.0`, instala-se por `github:danifc123/libPersonal#<tag>` (repositório privado, `dist/` versionado) e não tem QR code nem campo de código.
- Motivação e escopo: `proposal.md`; requisitos: specs.

## Goals / Non-Goals

**Goals:**
- Sessão segura no navegador e o fluxo completo de login com 2FA, testado sem backend real.
- A base (roteador, cliente, proxy, casca, proteção por papel) que as próximas telas reaproveitam sem refazer.
- `QrCode` e `CodeInput` publicados na lib antes do uso.

**Non-Goals:**
- Telas de admin, configurações, pacientes, modelos e laudos; recuperação de senha por e-mail; Playwright; mudança no backend; modo escuro ou tema por cliente além do padrão da lib.

## Decisions

**1. Mesma origem, sem CORS.** O Vite encaminha `/api` ao backend (`server.proxy`, alvo por variável de ambiente `VITE_API_TARGET`, padrão `http://localhost:8000`). Em produção, um proxy reverso serve estáticos e `/api` no mesmo domínio. Alternativa descartada: liberar CORS com credenciais no backend (amplia a superfície e o `SameSite=Strict` já pede mesma origem).

**2. Token só em memória.** Um módulo `session` guarda o access token numa variável de módulo e notifica o React por um store mínimo (`useSyncExternalStore`). Nada vai a `localStorage` ou `sessionStorage`. A sessão volta no carregamento por `POST /auth/refresh` (o cookie vai sozinho, `credentials: "same-origin"`). Alternativa descartada: persistir o access token (exposto a XSS, num sistema de dados de saúde).

**3. Cliente HTTP próprio e fino, sobre `fetch`.** `src/shared/api/client.ts` expõe `request<T>(method, path, options)`, monta JSON, injeta `Authorization: Bearer`, converte erro em `ApiError(status, detail)` (o `detail` do FastAPI, sem eco do corpo enviado) e faz a renovação: ao receber 401 em chamada autenticada, uma **promessa de refresh compartilhada** (single-flight) renova o token, e a requisição é repetida **uma vez**; se o refresh falha, a sessão é encerrada. As rotas `/auth/*` não passam pela renovação. A renovação devolve `renewed`, `expired` (401/403: encerra a sessão) ou `unavailable` (rede ou 5xx: mantém a sessão e repassa o erro); um contador de encerramentos da sessão faz uma renovação em andamento ser ignorada se o logout ocorrer antes da resposta. Alternativas descartadas: axios (dependência a mais para o que o `fetch` já faz) e uma biblioteca de dados (TanStack Query) agora; ela pode entrar quando houver listas e cache, numa fase própria.

**4. Etapas do login como máquina de estados explícita.** (Ajustes do apply: o `api.ts` devolve os tokens e quem abre a sessão é o hook, só se a tentativa ainda for a atual; um id de tentativa descarta respostas atrasadas depois de "voltar ao login". O backend devolve 401 igual para código errado e token temporário expirado e não emite 429, então nas etapas de código o 401 vira "Código inválido" com a saída "Voltar ao login"; o 429 fica tratado por precaução.) O estado da tela é uma união (`credentials | password | enroll | verify`) com o `challenge_token` só na etapa seguinte; ele vive no estado do componente do fluxo (memória), é descartado ao concluir ou ao falhar com 401 (volta ao login). `src/features/auth/` reúne `api.ts` (chamadas `/auth/*` tipadas), `use-login-flow.ts` (a máquina) e as telas `login-page`, `password-step`, `enroll-step`, `verify-step`, `recovery-codes-panel`.

**5. Cadastro do 2FA.** A etapa chama `/2fa/enroll`, mostra `QrCode` com a `otpauth_uri` e o segredo em texto (um `<code>` selecionável) como alternativa, e usa `CodeInput` para confirmar. Em `/2fa/confirm` o backend abre a sessão **e** devolve os códigos de recuperação: o painel os mostra com a opção de copiar e um `Checkbox` "Guardei os códigos" que habilita "Continuar"; só então a navegação segue. O segredo, a URI e os códigos ficam em estado local do passo e são anulados ao sair dele (o painel desmonta e não há cópia em contexto, store ou URL). A sessão aberta já existe no momento do painel, mas a rota autenticada só é liberada depois do "Continuar".

**6. Papel por claim, só para exibir.** `session` decodifica o payload do JWT (base64url, sem validar assinatura, que é do backend) para ler `role`. O guard `RequireRole` decide o que mostrar; qualquer 403 do backend vira "acesso negado". Token malformado equivale a sem sessão.

**7. Roteamento.** `react-router` (modo de dados com `createBrowserRouter`). Estrutura: `src/app/` (rotas raiz, provedores, casca), `src/shared/` (cliente, sessão, utilidades; **sem componentes de UI genéricos**) e `src/features/<nome>/` com suas rotas. A casca autenticada usa `AppShell`, `Sidebar` e `Topbar` da lib; os itens de menu entram junto de cada funcionalidade futura. Rotas: `/entrar` (fluxo), `/` (início autenticado, por ora uma saudação neutra e o menu vazio) e `*` (não encontrado). Cada funcionalidade exporta suas rotas (`features/auth/routes.tsx`) e `src/app/routes.tsx` só as agrega. O 403 do backend vira "acesso negado" pelo `errorElement` das rotas autenticadas, quando um carregamento ou ação da rota lança o `ApiError`; o cliente `request` não trata 403 por conta própria.

**8. Componentes na lib.**
- `QrCode`: SVG gerado no cliente a partir de uma dependência pequena e sem dependências próprias (escolhido no apply: `uqr`, licença MIT, ~79 KB publicado e sem dependências, contra ~555 KB do `qrcode-generator`; ele devolve só a matriz de módulos, e a lib desenha o SVG sem canvas nem DOM); props `value`, `size`, `label`, correção de erro nível `M`; `role="img"` com `aria-label`; erro tratado com mensagem acessível, sem lançar. O SVG usa cores dos tokens da lib com contraste alto (módulos escuros sobre fundo claro, inclusive no tema escuro, para o QR ser legível por câmeras).
- `CodeInput`: um `<input>` único (`inputMode="numeric"`, `autocomplete="one-time-code"`, `maxLength` = tamanho, `pattern`), que remove tudo que não é dígito na digitação e na colagem, com `onComplete(valor)` quando atinge o tamanho. Um campo só (não seis caixas) mantém a acessibilidade e o preenchimento automático do SMS ou do app. Integra com `Field`.
- Fluxo da lib: teste primeiro, `npm run lint`, `typecheck`, `test`, `build` (o `dist/` é versionado), commits na `dev` da lib, tag `v0.7.0`. O push e a tag só com confirmação, por ser outro repositório. Para desenvolver sem esperar a tag, o SaudIA usa `npm link` (ou `file:`) localmente, e a dependência fixada na tag só é gravada no `package.json` depois da publicação.

**9. Segurança no navegador.** Campos com `autoComplete` adequado (`username`, `current-password`, `new-password`, `one-time-code`) e sem cache do navegador onde couber; nenhum `console.*` nos módulos de auth; cabeçalho `Cache-Control` das respostas é do backend. O build não embute segredos: só `VITE_API_TARGET` (de desenvolvimento) é lido pelo Vite e não entra no bundle.

**10. Testes (Vitest + Testing Library, sem backend e sem rede).** O cliente é testado com `fetch` simulado: renovação em 401 uma vez, single-flight com várias requisições, falha do refresh encerra a sessão, `/auth/*` fora da renovação, erro sem eco de corpo. O fluxo de login é testado por tela com a API simulada (cada status do login, 401, 422, 429, token temporário expirado, códigos de recuperação mostrados e descartados). Testes de que nada vai a `localStorage`/`sessionStorage` e de que o `console` não recebe segredos (espiado). Guards por papel. Dados só fictícios. O E2E com Playwright e backend real fica para a fase do fluxo de laudo.

## Risks / Trade-offs

- [Instalar a lib privada do GitHub exige credencial na máquina e no CI] → o README da lib já documenta; o CI do SaudIA vai precisar de token de leitura (pendência registrada, fora desta mudança).
- [Access token só em memória: abrir outra aba exige novo refresh] → cada aba recupera a sessão pelo cookie; com rotação de refresh no backend, abas simultâneas podem se invalidar. Mitigação: o refresh é feito por uma aba por vez (single-flight) e, se falhar, o usuário volta ao login; observar no uso e, se incomodar, coordenar abas por `BroadcastChannel` em outra mudança.
- [Gerador de QR externo na lib] → escolhido sem dependências próprias e fixado por versão; é isolado atrás do `QrCode`, então trocar não afeta o SaudIA.
- [QR é um segredo na tela] → exibido só na etapa de cadastro, descartado ao sair; o aviso orienta a não fotografar nem compartilhar a tela.
- [Decodificar o JWT no cliente] → só para exibir; a autorização é do backend, que nega com 403.
- [Fluxo de duas etapas com a sessão já aberta durante o painel de códigos] → a rota autenticada só abre depois do "Continuar"; se o usuário fechar a aba antes, o 2FA já está ativo e os códigos podem ser regenerados em uma fase futura (hoje, o admin redefine o 2FA).
- [Versão `v0.7.0` da lib precisa existir antes de fixar] → a ordem das tarefas faz primeiro a lib (com `npm link`), depois o SaudIA.

## Open Questions

- Gerar de novo os códigos de recuperação sem o admin é uma necessidade real; o backend ainda não tem essa rota. Fica registrado para uma mudança futura de `identity` + tela de segurança da conta.
