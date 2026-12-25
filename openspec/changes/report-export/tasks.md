# Tasks

## 1. Dependências e fontes

- [x] 1.1 Adicionar `reportlab>=4,<5` e `python-docx>=1,<2` ao `pyproject.toml`, instalar no `.venv` (com confirmação do Daniel) e verificar que `import reportlab, docx` funciona e que `mypy` continua limpo (ajustar `ignore_missing_imports` só se a biblioteca não publicar tipos)
- [x] 1.2 Baixar as fontes livres dos lançamentos oficiais (Carlito e Liberation Sans, Serif e Mono, 4 variantes cada) para `backend/app/assets/fonts/`, com os textos de licença e um `FONTS.md` com origem e SHA-256 de cada arquivo; verificar que os 16 arquivos existem e que os SHA-256 conferem com o `FONTS.md`
- [x] 1.3 Incluir as fontes em `[tool.setuptools.package-data]` e escrever o teste que falha se a pasta de fontes não estiver onde o módulo procura; verificar o teste passando
- [x] 1.4 Teste primeiro, depois `services/export_fonts.py`: nome conhecido mapeia para a família livre, nome em maiúsculas e com espaços extras também, nome desconhecido cai em Carlito, negrito e itálico escolhem a variante; verificar `tests/unit/reports/test_export_fonts.py` passando

## 2. Substituição de marcadores

- [x] 2.1 Teste primeiro, depois `services/export_text.py`: campo fixo usa o valor do modelo, campo variável usa o valor do laudo, campo variável em branco vira vazio (nunca "None"), valor que contém `{{outro}}` não é expandido, `{{pagina}}` e `{{total_paginas}}` são preservados para o formato, quebras de linha são separadas em linhas; verificar `tests/unit/reports/test_export_text.py` passando
- [x] 2.2 Teste primeiro: valor com `<img src="x">`, `<font>` e `&` é entregue como texto literal pelo escape usado no PDF; verificar o teste passando

## 3. Renderizador de PDF

- [x] 3.1 Teste primeiro, depois o esqueleto de `services/pdf_renderer.py`: `render_pdf` devolve um PDF válido legível pelo `pypdfium2`, com tamanho (A4 e Letter) e orientação do modelo e margens aplicadas; verificar `tests/unit/reports/test_pdf_renderer.py` passando
- [x] 3.2 Títulos e textos com o campo preenchido, estilo da fonte nomeada, cor, alinhamento e espaçamento antes e depois; verificar nos testes que o texto de cada bloco aparece na ordem da estrutura e que nenhum `{{` aparece
- [x] 3.3 Fundo, borda por lado e preenchimento de bloco (embrulho em tabela de uma célula) e divisória com cor e espessura; verificar com teste que o texto continua extraível e que o PDF abre
- [x] 3.4 Tabela estilizada (fundo e fonte do cabeçalho, grade, listras, pesos de largura, alinhamento por coluna, cabeçalho repetido ao quebrar de página) e bloco `row` com 2 e 3 células; verificar o texto de todas as células no PDF e uma tabela longa em mais de uma página
- [x] 3.5 Imagens: bloco ligado a uma cópia aparece no tamanho do bloco; bloco sem arquivo ou sem cópia vira espaço em branco sem falhar; verificar com testes de imagem presente e ausente (imagens geradas por `tests/support/images.py`)
- [x] 3.6 Cabeçalho e rodapé repetidos, cabeçalho só na primeira página, "Página X de Y" pela montagem em duas passadas; verificar em um laudo de duas ou mais páginas que cada página mostra o próprio número e o total
- [x] 3.7 Fontes embutidas: verificar com teste que o `/BaseFont` do PDF tem prefixo de subconjunto de Carlito ou de Liberation e que o PDF abre sem as fontes instaladas no sistema

## 4. Renderizador de Word

- [x] 4.1 Teste primeiro, depois o esqueleto de `services/docx_renderer.py`: `render_docx` devolve um `.docx` que o `python-docx` reabre, com tamanho, orientação e margens do modelo; verificar `tests/unit/reports/test_docx_renderer.py` passando
- [x] 4.2 Títulos e textos como parágrafos editáveis, com fonte pelo nome do modelo, tamanho, negrito, itálico, cor, alinhamento e espaçamento; verificar o texto dos parágrafos, a fonte do run e que nenhum `{{` aparece
- [x] 4.3 Fundo, borda e preenchimento (`w:shd`, `w:pBdr`, `w:tcPr`) e divisória como parágrafo com borda inferior; verificar a presença do XML esperado no documento
- [x] 4.4 Tabela estilizada e bloco `row` como tabelas do Word com larguras pelos pesos; verificar o número de tabelas, de linhas e de colunas e o texto de cada célula
- [x] 4.5 Imagens por `add_picture` no tamanho do bloco e espaço em branco quando ausente; verificar com teste de imagem presente e ausente
- [x] 4.6 Cabeçalho e rodapé do documento, cabeçalho distinto na primeira página e campos `PAGE` e `NUMPAGES`; verificar o texto nas seções de cabeçalho e rodapé e o XML dos campos

## 5. Serviço e rota

- [x] 5.1 Teste de integração primeiro, depois `services/export_service.py`: valida estado (só aprovado), carrega conteúdo e as imagens citadas (decifradas uma vez cada) e chama o renderizador; verificar 409 em rascunho, gerando, falho e aprovado-depois-editado, e conteúdo ilegível tratado como 409
- [x] 5.2 Teste de integração primeiro, depois `routers/report_export.py` (reutilizando `get_report_service`) e o registro em `main.py`: `GET /api/v1/reports/{id}/export?format=pdf|docx`; verificar 200 em PDF e em Word, 422 de formato inválido ou ausente, 404 idêntico para laudo alheio e inexistente, 403 do admin e 401 sem token
- [x] 5.3 Cabeçalhos da resposta: `Content-Type` correto, `Content-Disposition` com nome neutro `laudo-<8 do id>.<ext>`, `Cache-Control: no-store` e `X-Content-Type-Options: nosniff`; verificar com teste de que o nome do arquivo não traz nome de paciente nem de modelo
- [x] 5.4 Estender a varredura de rotas de `tests/unit/identity/test_role_access.py` à rota nova; verificar o teste passando

## 6. Privacidade, fluxo completo e fechamento

- [x] 6.1 Teste de log: com valores fictícios reconhecíveis, exportar em PDF e em Word e tentar um rascunho; verificar com `caplog` que nenhum registro traz os valores nem bytes e que as linhas de log batem exatamente com `event=report_exported …` e `event=report_export_refused …`
- [x] 6.2 Teste de que a exportação não guarda nada: contar linhas das tabelas antes e depois de exportar duas vezes e verificar que a pasta temporária do teste continua vazia
- [x] 6.3 Teste de fluxo completo: importar modelo com IA simulada, enviar logo, confirmar, criar laudo, gerar com IA simulada, aprovar e exportar em PDF e em Word, verificando o logo e os valores nos dois arquivos
- [x] 6.4 Rodar a suíte completa (`pytest`), `ruff check`, `ruff format --check` e `mypy app`; verificar tudo limpo e o `Dockerfile` construindo a imagem com as fontes, se o Docker estiver disponível
- [x] 6.5 Registrar a nota do dia em `NOTAS-ATUALIZACAO-README.md` (fora do git): rota nova, formatos, fontes, dependências e o aviso de fidelidade só confirmada com modelo real; verificar que o arquivo foi atualizado

## Workflow follow-up

- Rodar `/revisar-spec` ao terminar o apply, antes do verify.
- Verificar, arquivar e commitar o arquivamento, cada passo com confirmação.
