# Proposal

## Why

O backend já importa o PDF do modelo, extrai a estrutura com a IA do profissional, permite revisar, confirmar, reimportar e excluir (`template-import`, `template-management`, `template-structure`), mas o profissional não tem nenhuma tela para isso. Sem um modelo confirmado não há geração de laudo, que é o centro do produto. Sem a credencial de IA cadastrada, a importação responde 409; por isso a tela da credencial entra nesta fase. A revisão completa da estrutura (estilos, tabelas, imagens) é grande demais para entrar junto: esta fase entrega o fluxo importar → acompanhar → revisar o essencial → confirmar.

## What Changes

- Nova tela de **credencial de IA** em `/configuracoes/ia`: provedor, modelo, chave (enviada, nunca devolvida; só a versão mascarada aparece) e URL base opcional; salvar, testar e remover.
- Nova **lista de modelos** em `/modelos`, com nome, estado (importando, em revisão, confirmado, falhou) e data; abrir, reimportar, baixar o original e excluir.
- **Importar modelo** em `/modelos/importar`: nome, arquivo PDF (até 10 MB) e declaração obrigatória de que o PDF não contém dado de paciente; avisa claramente quando falta a credencial de IA.
- **Acompanhar a importação**: consulta periódica enquanto o estado for "importando"; em "falhou" mostra uma mensagem fixa por código de erro, com reimportar ou enviar de novo.
- **Revisar o modelo** em `/modelos/:id`: editar o nome; lista de campos com alternância entre **fixo** (com valor) e **variável** (com instrução para a IA e tipo); lista dos blocos de título e texto com os marcadores `{{campo}}` destacados e o texto editável; os demais blocos (tabela, linha, imagem, divisória), os estilos e a página são exibidos como resumo e preservados no envio. Aviso de que editar um modelo confirmado o devolve para revisão. Botão "Ver original" para conferir o PDF ao lado. **Confirmar** o modelo.
- Menu lateral "Modelos" e "Credencial de IA", só para o papel `profissional`.
- Cliente HTTP passa a aceitar envio multipart (`FormData`) e download de arquivo.
- Novo componente `FileInput` na `libPersonal` (tag `v0.9.0`), com seleção e remoção do arquivo e rótulos em pt-BR.
- Backend (pequeno): respostas de `/api/v1/templates` e `/api/v1/ai-credential` enviam `Cache-Control: no-store`.
- Privacidade: nome do arquivo, nome do modelo, conteúdo e estrutura nunca vão para aviso, título da aba, URL, console ou armazenamento; chave de IA nunca fica em estado depois do envio.

Fora de escopo: editor de estilos, tabelas, linhas e imagens do modelo; pré-visualização renderizada; envio de imagens do modelo (assets); busca, filtro e paginação da lista de modelos; troca de provedor com assistente; qualquer tela de laudo ou de Drive.

## Capabilities

### New Capabilities
- `frontend-templates`: telas de lista, importação, acompanhamento, revisão essencial (campos fixos e variáveis, texto dos blocos), confirmação, reimportação, original e exclusão de modelos, com a privacidade no navegador e o acesso por papel.
- `frontend-ai-credential`: tela da credencial de IA do profissional (salvar, testar, remover), sem expor a chave.

### Modified Capabilities
- `ui-library-components`: passa a exigir o componente `FileInput` na `libPersonal` e sua publicação na tag `v0.9.0`.
- `template-management`: as respostas da API de modelos passam a proibir cache (`Cache-Control: no-store`).
- `ai-credentials`: as respostas da API da credencial passam a proibir cache.

## Impact

- **Frontend** (`d:\SaudIA\frontend`): novas features `templates` e `ai-credential`, rotas e itens de menu, extensão do `request()` para `FormData` e download, `libpersonal-ui` atualizada de `v0.8.0` para `v0.9.0`.
- **libPersonal** (`d:\libPersonal`, outro repositório): `FileInput` com testes, commit, `dist/` reconstruído e tag `v0.9.0`; push só com autorização.
- **Backend** (módulos `templates` e `identity`): apenas o cabeçalho `Cache-Control` no prefixo das duas APIs, reaproveitando o middleware existente; sem mudança de modelo, migração ou contrato JSON.
- **Módulos afetados:** `templates` e `identity` (cabeçalho); nenhuma regra de negócio muda.
- **LGPD / privacidade:** o PDF do modelo não deve ter dado de paciente (a declaração é obrigatória e o servidor a exige), mas a estrutura pode conter texto da clínica. Mitigações: dados só em memória (cache esvaziado no logout), `no-store`, nenhum conteúdo em toast, título, URL, console ou armazenamento, chave de IA só no envio e nunca devolvida, e isolamento entre profissionais garantido pelo backend (RLS + filtro). Testes usam apenas conteúdo fictício.
