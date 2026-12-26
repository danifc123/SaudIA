# Design

## Context

Motivação e escopo em `proposal.md`; requisitos nos specs. Estado atual relevante:

- O frontend (fase `frontend-patients`) tem feature por pasta, `request<T>()` só JSON com renovação única do token, TanStack Query com cache só em memória esvaziado ao fim da sessão, `RequireRole` agregado em `app/routes.tsx`, menu por papel em `app/navigation.ts` e o middleware `no_store` do backend registrado por prefixo.
- A API `/api/v1/templates` (só do profissional): `POST` multipart (`file`, `name`, `declaration`) responde 202; `GET` lista (array, `status`, `limit`, `offset`) e detalhe (com `content`); `PATCH` aceita `name` e/ou `content` inteiro; `POST /{id}/confirm`, `POST /{id}/reimport`, `GET`/`DELETE /{id}/original`, `DELETE /{id}`. Erros: 404 igual para inexistente e de outro dono; 409 (nome repetido, sem credencial de IA, estado inválido, original ausente); 422 (PDF, declaração, estrutura). `error_code` na falha da importação; mensagem livre do provedor nunca é exposta.
- A API `/api/v1/ai-credential`: `PUT`, `GET` (404 sem credencial), `DELETE`, `POST /test`. A resposta traz provedor, modelo, endereço base e `masked_key`, nunca a chave. Provedores existentes: `anthropic`, `gemini`, `openai`, `openai_compatible`.
- A estrutura (`content`) tem `schema_version` 1 ou 2, `page`, `styles`, `blocks` (heading, text, table, image, divider, row) e `fields` (`id`, `label`, `kind` fixed|variable, `data_type`, `value`, `instruction`). Blocos de título e texto citam campos com `{{id}}`. Editar a estrutura devolve o modelo confirmado para "em revisão".
- A `libPersonal` (v0.8.0) tem `Field`, `Input`, `Textarea`, `Select`, `Switch`, `Checkbox`, `Table`, `Modal`, `Toast`, `Badge`, `Progress`, `Spinner`, mas não tem seleção de arquivo.

## Goals / Non-Goals

**Goals:**
- Entregar o fluxo importar → acompanhar → revisar o essencial → confirmar, e a credencial de IA que o destrava.
- Preservar a estrutura que a tela não edita, para a revisão parcial não corromper o modelo.
- Manter conteúdo de modelo e chave de IA fora de URL, aviso, console e armazenamento.

**Non-Goals:**
- Editar estilos, tabelas, linhas, imagens e página; pré-visualização renderizada; envio de imagens (assets) do modelo.
- Busca, filtro ou paginação da lista; contrato novo no backend (só o cabeçalho `Cache-Control`).
- Persistir cache entre recargas.

## Decisions

**1. Cliente HTTP ganha `FormData` e download.** `request()` passa a aceitar `body` do tipo `FormData`: não define `Content-Type` (o navegador põe o `boundary`) e não serializa. Um irmão `requestFile()` devolve o `Blob` do PDF original. Os dois reaproveitam o mesmo `send` e a renovação única do token; a repetição após 401 reenvia o mesmo `FormData`, que não é consumido. *Alternativa:* `fetch` direto na feature, descartada por duplicar token e renovação.

**2. Acompanhamento por `refetchInterval`.** `useTemplate(id)` usa `refetchInterval` de 3 s enquanto `status === 'importing'` e `false` nos demais estados; a lista usa o mesmo critério enquanto algum modelo estiver importando. Sem websocket: o backend não tem push e a importação leva segundos a poucos minutos. O intervalo só vale com a aba visível (padrão do Query). `retry` herda a regra do cliente (não repete 4xx). O acompanhamento automático tem teto de 5 minutos (`IMPORT_POLL_LIMIT_MS`): depois dele a tela para de consultar, avisa que a importação está demorando e oferece "Continuar acompanhando", que reinicia a contagem.

**3. Estrutura editada por cópia, nunca reconstruída.** O tipo `TemplateContent` descreve só o que a tela lê (`fields`, e `blocks` com `id`/`type`/`text`) e mantém o restante como `unknown` por um índice de campos desconhecidos. As edições são funções puras (`switchFieldKind`, `updateField`, `setBlockText`) que devolvem uma cópia com os demais campos intocados; o `PATCH` envia `{ content }` inteiro. Teste de regressão com estrutura rica (tabela, linha, imagem, estilos) garante que o envio é idêntico ao recebido, exceto o que foi editado. *Alternativa:* modelar toda a estrutura no TypeScript, descartada por duplicar o schema do backend e quebrar a cada campo novo.

**4. Alternar fixo/variável.** Ao tornar variável, o valor sai da cópia (`value` removido) e a instrução é exigida; ao tornar fixo, a instrução é descartada na tela (o backend a ignora) e o valor é exigido. A validação local espelha as regras do backend para dar o erro no campo antes de enviar; a resposta 422 continua sendo a regra final e é mostrada no formulário.

**5. Blocos: editáveis só título e texto.** `BlockList` mostra cada bloco: título e texto como `Textarea` com os marcadores `{{campo}}` destacados numa linha de visualização, os demais como uma linha de resumo ("Tabela, 3 colunas", "Imagem"). Tabelas, linhas e imagens ficam só leitura. Os marcadores `{{pagina}}` e `{{total_paginas}}` não são campos e aparecem como estão.

**6. Aviso antes de editar modelo confirmado.** O botão de salvar de um modelo confirmado abre uma confirmação ("Este modelo voltará para revisão e precisará ser confirmado de novo"). Depois do `PATCH`, o estado devolvido pelo servidor é o que a tela mostra.

**7. Mensagens de falha por código.** Um mapa fixo `códigoDeErro → mensagem pt-BR` cobre `ai_invalid_key`, `ai_rate_limit`, `ai_unavailable`, `ai_timeout`, `ai_invalid_response` e os demais códigos da importação, com mensagem genérica para código desconhecido. Nunca se exibe texto livre vindo da API além do `detail` de negócio já tratado nos formulários (409/422), que não contém dado de modelo. `ApiError.hasDetail` só é verdadeiro quando o `detail` é um texto; listas de validação do FastAPI (que podem ecoar o valor enviado) são descartadas e viram a mensagem genérica da tela. Na reimportação, 409 mostra "O PDF original não existe mais" e atualiza as consultas. O teste da credencial usa o mesmo mapa.

**8. Credencial: chave só no envio.** O campo da chave é `type="password"` com `autoComplete="off"`, vive apenas no estado do formulário, é limpo só quando o servidor aceita o salvamento (em erro continua preenchida) e nunca é lido de volta; a mutação de salvar usa `gcTime: 0` e `reset()` para a chave não ficar no cache do Query; a tela mostra `masked_key`. Sem credencial (404 no `GET`), o formulário abre vazio. Remover pede confirmação (`Modal` composto no SaudIA, como na exclusão de paciente).

**9. `FileInput` na lib.** Props: `file`, `onChange(file | null)`, `accept`, `disabled`, rótulos pt-BR configuráveis (escolher, trocar, remover), integra-se a `useFieldControl`. Mostra nome e tamanho. Criado com TDD na `libPersonal`, `npm run build` antes do commit, tag `v0.9.0`. O SaudIA só atualiza a versão fixada depois da tag, com autorização para o push.

**10. Validação do PDF no cliente.** Antes de enviar: tipo `application/pdf` ou extensão `.pdf` e tamanho de até 10 MB. É só conveniência; o servidor valida o conteúdo de verdade e a mensagem dele é exibida quando recusar.

**11. `no-store` no backend.** Reaproveita `register_no_store` com os prefixos `/api/v1/templates` e `/api/v1/ai-credential`, mantendo a correspondência exata do prefixo. Testes de integração cobrem listagem, detalhe, 404, 409, 422 e 401 das duas APIs.

**12. Rotas, menu e acesso.** `features/templates/routes.tsx` (`/modelos`, `/modelos/importar`, `/modelos/:id`) e `features/ai-credential/routes.tsx` (`/configuracoes/ia`), agregadas em `app/routes.tsx` sob `RequireRole roles={['profissional']}`. `NAVIGATION_ITEMS` ganha "Modelos" e "Credencial de IA".

**13. Privacidade na camada de UI.** Toasts com texto fixo por ação. O título da aba não muda por modelo. Sem `console.*`. O nome do arquivo escolhido aparece só no `FileInput` (DOM) e nunca em toast, URL ou armazenamento. O PDF original é aberto por `Blob` em memória e a URL temporária é revogada 30 s depois, tempo para a aba carregar o arquivo.

## Risks / Trade-offs

- **Revisão parcial** → o profissional não edita tabelas, estilos nem imagens; um modelo extraído com erro nesses pontos só se corrige reimportando. Mitigação: "Ver original" para comparar, e a próxima fase de edição completa.
- **Preservar o que a tela não edita** → depende de cópias sem perda. Mitigação: teste de regressão com estrutura rica e `schema_version` 1 e 2.
- **Polling** → carga extra enquanto importa. Mitigação: intervalo de 3 s, só aba visível e só no estado "importando".
- **Chave de IA no navegador** → existe no campo até salvar. Mitigação: campo de senha, limpo ao salvar, sem log nem armazenamento, resposta `no-store`.
- **Blob do PDF em memória** → o PDF do modelo pode ter conteúdo da clínica. Mitigação: URL temporária revogada, sem gravar em armazenamento.
- **Lib em outro repositório** → ordem obrigatória lib → tag → SaudIA. Sem a tag, o SaudIA não avança.
- **Credencial é pré-requisito** → sem ela o profissional não importa; a tela de importação orienta com link direto.

## Migration Plan

1. `FileInput` na lib, tag `v0.9.0` (push com autorização).
2. Backend: `no-store` nas duas APIs, com testes.
3. Frontend: cliente com `FormData`/download, atualização da lib, credencial de IA, lista, importação, acompanhamento, revisão, rotas e menu.
4. Sem migração de banco nem mudança de contrato; reverter é remover as rotas e voltar a versão da lib.
