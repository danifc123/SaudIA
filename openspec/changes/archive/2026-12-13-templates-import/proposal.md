# Proposal

## Why

Todo o valor do SaudIA depende de o laudo sair com o layout do próprio profissional. Hoje não existe o módulo `templates`: o profissional não tem como mandar o PDF do seu modelo, ter a estrutura extraída pela IA e marcar o que é fixo e o que muda por paciente. A Fase 3a já entregou a base de IA, a credencial por profissional e a fila; esta mudança usa essa base para a primeira funcionalidade de produto.

## What Changes

- Novo módulo `templates` (`models/ schemas/ routers/ services/ repositories/`) com a tabela `templates` (migração 0005), isolada por RLS e por filtro de dono.
- Importação do modelo: o profissional envia o PDF, declara que ele não contém dado de paciente e recebe um modelo em estado "importando". A extração roda na fila (nunca na requisição): o worker converte as páginas em imagens, envia ao provedor de IA do próprio profissional e valida a estrutura devolvida.
- Estrutura do modelo em JSON versionado: página, fontes, cores, blocos (títulos, textos, tabelas, imagens/logo, linhas) e campos, cada campo marcado como **fixo** ou **variável** (com instrução para a IA preencher).
- Revisão pelo profissional: editar nome, blocos e campos, alternar fixo/variável e confirmar. Só modelo confirmado fica apto a gerar laudos nas fases seguintes.
- Vários modelos por profissional (avaliação, evolução, alta etc.), listagem, consulta, exclusão e reimportação.
- PDF original guardado criptografado no banco, visível só ao dono (download pela API), com exclusão a qualquer momento, sem apagar o modelo já extraído.
- Falhas de importação com código padronizado (chave inválida, PDF ilegível, resposta inválida da IA), sem conteúdo em log.
- Novas dependências: renderização de PDF (`pypdfium2` e Pillow) e `python-multipart` para o upload.

## Capabilities

### New Capabilities
- `template-import`: envio do PDF do modelo, declaração de ausência de dado de paciente, guarda criptografada do original, extração por IA em segundo plano e estados/erros da importação.
- `template-structure`: formato JSON versionado do modelo (página, estilos, blocos, campos fixos e variáveis) e as regras de validade que a extração e a edição respeitam.
- `template-management`: listagem, consulta, edição, confirmação, reimportação e exclusão de modelos, download e exclusão do PDF original, e isolamento entre profissionais.

### Modified Capabilities
<!-- Nenhuma: nenhum requisito das specs existentes muda. -->

## Impact

- **Módulos afetados:** `templates` (novo); `identity` (uso do `AICredentialService` por interface pública); `shared/jobs` (novo tipo de tarefa `template.import`); `shared/ai` (envio de imagens); `app/worker.py` (registro do executor). `reports`, `patients` e `integrations` não são tocados.
- **API:** novos endpoints sob `/api/v1/templates`, exclusivos do profissional; o admin recebe 403 e nunca vê modelo nem original.
- **Banco:** migração 0005 com a tabela `templates`, `ENABLE`+`FORCE` RLS e política por dono.
- **Dependências:** `pypdfium2` (licença permissiva), `Pillow`, `python-multipart`.
- **LGPD/privacidade:** o PDF enviado é um modelo em branco, mas pode ser um laudo preenchido por engano. Por isso o envio exige declaração explícita (registrada com data), o original fica criptografado, só o dono o acessa e ele pode ser apagado a qualquer momento. As páginas só vão ao provedor de IA do próprio profissional, com a chave dele. Nenhum conteúdo de PDF, imagem, estrutura ou resposta da IA entra em log, mensagem de erro ou payload da fila (a tarefa leva só o identificador do modelo). Sem dado de paciente, a pseudonimização não se aplica nesta fase.

## Fora do escopo

- Geração do laudo, preenchimento dos campos variáveis e pseudonimização (fase `reports`).
- Editor de texto rico, exportação em PDF/Word e tela de revisão visual (frontend, depende da `libPersonal`).
- Upload e armazenamento da imagem do logo: o logo é detectado como bloco de imagem (posição e tamanho), mas o arquivo da imagem fica para a fase do editor/exportação.
- Detecção automática de dado de paciente no PDF enviado (vale a declaração do profissional).
- OCR local, modelos de IA sem visão, e importação de formatos que não sejam PDF.
- Histórico de versões do modelo e compartilhamento de modelos entre profissionais.
