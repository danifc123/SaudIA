# Proposal

## Why

O backend já expõe toda a API (login com 2FA, usuários, chave de IA, Drive, pacientes, modelos, laudos e exportação), mas o frontend ainda é uma página em branco. Sem sessão no navegador nenhuma funcionalidade pode ser construída. Esta mudança entrega a base do frontend e o primeiro fluxo real, o login com 2FA, e é o pré-requisito das demais telas (configurações, pacientes, modelos e laudos).

## What Changes

- **Base do frontend:** instalar a `libPersonal` com versão fixada, adicionar rotas, um cliente HTTP, o contexto de sessão e o proxy de desenvolvimento do Vite para `/api` (mesma origem, sem CORS).
- **Sessão:** o access token fica só em memória; o refresh token continua no cookie `HttpOnly` que o backend já define. Ao recarregar a página, a sessão é recuperada por `POST /api/v1/auth/refresh`. O cliente renova o token uma vez ao receber 401 e encerra a sessão se a renovação falhar.
- **Telas de acesso:** login (e-mail e senha), troca obrigatória da senha temporária, cadastro do 2FA (QR code, confirmação por código e exibição única dos códigos de recuperação) e verificação do código no login (TOTP ou de recuperação).
- **Casca autenticada:** layout com `AppShell` da lib, saudação neutra, logout e rotas protegidas por papel (admin x profissional). O papel vem da claim `role` do access token; a autorização de verdade continua no backend.
- **Dois componentes novos na `libPersonal`**, publicados antes de usar no SaudIA: `QrCode` (desenha um texto como QR em SVG, no navegador) e `CodeInput` (campo de código de 6 dígitos, com colagem, foco automático e `autocomplete="one-time-code"`). Saem na tag `v0.7.0` da lib.

Fora do escopo: telas de admin (contas), configurações (chave de IA, Drive), pacientes, modelos e laudos; Playwright (entra na fase do fluxo de laudo); recuperação de senha por e-mail; qualquer mudança no backend.

## Capabilities

### New Capabilities
- `frontend-auth`: sessão no navegador (token em memória, refresh por cookie, renovação e logout), telas de login, troca de senha, cadastro e verificação do 2FA, e rotas protegidas por papel.
- `ui-library-components`: componentes `QrCode` e `CodeInput` da `libPersonal` (repositório próprio), com acessibilidade e textos em pt-BR.

### Modified Capabilities
- `frontend-foundation`: passa a incluir a `libPersonal` com versão fixada, as chamadas à API pela mesma origem (proxy de desenvolvimento) e o roteamento por funcionalidade.

## Impact

- **Módulos do backend afetados:** nenhum. Só são consumidos os contratos já existentes de `identity` (`/auth/*`).
- **Privacidade (LGPD):** o frontend não grava token em `localStorage`, `sessionStorage` nem cookie legível por script; não loga senhas, códigos, segredos TOTP, códigos de recuperação nem tokens; o segredo e a URI do 2FA só existem na tela de cadastro e são descartados ao sair dela. Nenhum dado de paciente é tocado.
- **Código:** `frontend/` (dependências, `src/app`, `src/shared`, `src/features/auth`, testes) e o repositório `libPersonal` (novos componentes, build do `dist/`, tag `v0.7.0`).
- **Dependências:** `react-router`, a `libPersonal` fixada em `v0.7.0` e, dentro da lib, um gerador de QR pequeno e sem dependências.
- **Operação:** a tag e os commits da lib são feitos com confirmação à parte, por serem outro repositório.
