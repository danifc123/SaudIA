# Proposal

## Why

O fluxo termina quando o profissional leva o laudo aprovado para fora do sistema: o PDF vai ao paciente e o Word serve para ajuste. Hoje o laudo é aprovado e fica só dentro do SaudIA. A estrutura v2 do modelo e as imagens do laudo já existem (`template-fidelity`), então falta o último passo: transformar o laudo aprovado em PDF e em Word que reproduzam o design do modelo da profissional, "tudo igual".

## What Changes

- **Rota de exportação.** `GET /api/v1/reports/{id}/export?format=pdf|docx` devolve o arquivo do laudo, gerado na hora e **sem ser guardado**. Só laudo **aprovado** é exportado (409 nos demais), com 404 idêntico para laudo de outro dono, 403 para o admin e 422 para formato desconhecido.
- **Preenchimento do texto.** Os marcadores `{{campo}}` dos blocos são trocados pelo valor do campo: o valor guardado nos campos fixos e o valor do laudo nos variáveis (em branco quando o campo ficou sem valor). `{{pagina}}` e `{{total_paginas}}` viram o número da página no cabeçalho e no rodapé.
- **PDF (`reportlab`).** O PDF é o formato de fidelidade: página, margens, cabeçalho e rodapé repetidos, tabelas estilizadas, blocos lado a lado, imagens e cores do modelo, com fontes embutidas.
- **Word (`python-docx`).** O Word usa os recursos nativos dele (cabeçalho e rodapé do documento, tabelas, campo de número de página) e fica editável. Reproduz o design no que o Word permite.
- **Fontes livres embutidas.** O nome da fonte pedido pelo modelo é mapeado para a fonte livre de métrica equivalente (Carlito no lugar de Calibri; Liberation Sans, Serif e Mono no lugar de Arial, Times New Roman e Courier New), com uma fonte padrão para nomes desconhecidos. Os arquivos de fonte entram no repositório e na imagem Docker.
- **Imagens.** O renderizador lê as cópias de imagem do próprio laudo (`report_assets`); uma imagem ausente vira espaço em branco do tamanho do bloco.
- **Cabeçalhos de resposta.** `Content-Disposition` com nome neutro (sem nome do paciente nem do modelo), `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`.
- **Dependências novas:** `reportlab` e `python-docx` (duas instalações novas, com varredura de dependências pelo CI).

## Capabilities

### New Capabilities
- `report-export`: exportação do laudo aprovado em PDF e em Word, com preenchimento dos campos, reprodução do design do modelo, fontes livres embutidas, regras de acesso e ausência de conteúdo em log.

### Modified Capabilities
- `report-review`: o requisito de aprovação deixa de dizer que a exportação é uma fase seguinte e passa a dizer que o estado "aprovado" é a condição da exportação.

## Impact

- **Módulos afetados:** `reports` (service de exportação, renderizadores de PDF e de Word, mapeamento de fontes, rota nova). O `reports` lê somente o schema público `TemplateStructure` do `templates`, como já faz. `templates` não muda.
- **API:** uma rota nova, `GET /api/v1/reports/{id}/export`. Nenhuma outra muda.
- **Banco:** nenhuma migração. O arquivo não é guardado.
- **Dependências e infraestrutura:** `reportlab` e `python-docx` em `pyproject.toml`; pasta de fontes livres (licenças SIL OFL e Apache 2.0) em `backend/` e copiada pelo `Dockerfile` existente.
- **LGPD/privacidade:** o arquivo contém dado clínico do paciente e vai direto na resposta ao profissional dono, sem cópia em disco, cache nem log. A resposta usa `no-store` e nome de arquivo neutro. O registro de auditoria guarda só ids, formato e código. Nenhum dado vai a serviço externo (nenhuma IA, nenhum conversor online).
- **Revisão humana:** reforçada. A exportação só existe para laudo aprovado, e editar um laudo aprovado o devolve a rascunho, o que bloqueia a exportação até nova aprovação.

## Fora do escopo

- A tela de exportação e o botão de baixar (frontend, depende da `libPersonal`).
- Guardar o arquivo exportado, histórico de exportações e envio por e-mail.
- Assinatura digital, PDF/A, marca d'água, carimbo de aprovação e senha no arquivo.
- Garantia de que o Word seja idêntico ao PDF página por página (a quebra de página do Word é decidida pelo Word).
- Conversão de PDF para Word ou de Word para PDF, e qualquer conversor externo.
- Medir a fidelidade da estrutura que a IA devolve (depende de chave de IA real e da revisão da profissional).
- Fontes além das mapeadas (Carlito e as três Liberation); fonte não mapeada usa a padrão.
