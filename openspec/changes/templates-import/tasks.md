# Tasks

## 1. Base compartilhada

- [x] 1.1 Adicionar `pypdfium2`, `Pillow` e `python-multipart` às dependências de runtime e verificar que `pip install -e .`, `make lint` e a imagem Docker constroem
- [x] 1.2 Teste falho, depois `encrypt_bytes`/`decrypt_bytes` em `shared/crypto` (ida e volta, chave errada falha, texto cifrado não contém o original); verificar com testes unitários
- [x] 1.3 Teste de contrato falho, depois confirmar que os adaptadores de IA enviam anexos `image/png` no formato de cada provedor (Claude, OpenAI/compatível, Gemini); verificar com os testes de contrato passando
- [x] 1.4 Teste falho, depois `AICredentialService.exists()` como método público do `identity`; verificar com teste de integração (com e sem credencial, e isolado por dono)

## 2. Estrutura do modelo (`templates`)

- [x] 2.1 Criar o módulo `templates` (pastas padrão) e, com testes falhos antes, `TemplateStructure` com versão, página, estilos, blocos e campos; verificar que uma estrutura válida faz ida e volta idêntica e versão desconhecida é recusada
- [x] 2.2 Testes falhos, depois os validadores: ids de bloco únicos, referência a campo inexistente, campo fixo sem valor, campo variável sem instrução e descarte de valor de exemplo no variável; verificar com testes unitários de cada cenário da spec `template-structure`
- [x] 2.3 Teste falho, depois os limites (blocos, campos, tamanho de texto); verificar que a estrutura acima do limite é recusada

## 3. Persistência e isolamento

- [x] 3.1 Teste de migração falho, depois migração 0005 (`templates`, índice único por dono+nome sem caixa, CHECK de estado, RLS `ENABLE`+`FORCE` e política por dono); verificar com `upgrade`/`downgrade` e teste de modelos equivalentes ao esquema
- [x] 3.2 Testes de integração do isolamento por RLS (leitura sem filtro, inserção em nome de outro dono, alteração e exclusão ignoradas) antes do repository; verificar que falham sem a política e passam com ela
- [x] 3.3 Modelo e repository filtrando por dono (add, get, list com filtro de estado e paginação, save, delete) e erro de nome repetido; verificar com testes de integração, incluindo o original cifrado no banco

## 4. Regras de negócio (service)

- [x] 4.1 Testes falhos, depois `TemplateService`: criar modelo em `importing` (credencial exigida, declaração obrigatória gravada com data, nome repetido) e enfileirar `template.import` só com o `template_id`; verificar com testes de integração e payload sem conteúdo
- [x] 4.2 Testes falhos, depois edição, confirmação e a máquina de estados (edição volta a `review`, 409 em `importing` e `failed`, confirmar só em `review`); verificar com um teste por transição
- [x] 4.3 Testes falhos, depois reimportação (409 sem original), exclusão do original e exclusão do modelo; verificar que nada do modelo resta no banco após excluir

## 5. Importação em segundo plano

- [x] 5.1 Testes falhos, depois validação do upload (cabeçalho `%PDF-`, tamanho, páginas, protegido/corrompido) e renderização das páginas em PNG; verificar com PDFs fictícios gerados nos testes
- [x] 5.2 Teste falho, depois montagem do prompt de extração (inclui o JSON Schema, instruções de nunca copiar valores) sem registrar conteúdo; verificar que o pedido ao provedor falso traz só as imagens e as instruções
- [x] 5.3 Testes falhos, depois executor `template.import` com o contrato do runner (sucesso grava `review`; erro repetível levanta com tentativas sobrando; permanente ou última tentativa grava `failed` com código e retorna); verificar cada cenário da spec `template-import`
- [x] 5.4 Registrar o executor em `app/worker.py` (função de registro do módulo, sem `shared` importar módulo) e verificar com teste unitário e importação isolada do worker
- [x] 5.5 Teste de log falho, depois logger `saudia.templates`: texto do PDF, prompt, estrutura e resposta da IA nunca aparecem em log, erro ou payload; verificar com strings reconhecíveis em sucesso e falha

## 6. API REST

- [x] 6.1 Testes falhos, depois `POST /api/v1/templates` (multipart, 202, 422 sem declaração, não-PDF e acima do limite, 409 nome repetido e sem credencial, 403 admin); verificar com testes HTTP
- [x] 6.2 Testes falhos, depois `GET` lista e detalhe, `PATCH`, `POST /confirm` e `POST /reimport`; verificar que as respostas não trazem o original nem mensagem livre de erro
- [x] 6.3 Testes falhos, depois `GET`/`DELETE /{id}/original` e `DELETE /{id}` com `Cache-Control: no-store` e nome de arquivo fixo; verificar que o PDF baixado é igual ao enviado e que o 404 vem depois de apagar
- [x] 6.4 Testes de isolamento HTTP (404 idêntico ao inexistente em todas as rotas para outro profissional, listagem isolada, 403 admin) e varredura de rotas exigindo o service ligado ao banco; verificar com os testes passando

## 7. Integração e fechamento

- [x] 7.1 Teste ponta a ponta com HTTP simulado: upload, worker processa com resposta válida da IA, `review`, edição, confirmação; e o caminho de falha; verificar com os testes passando
- [x] 7.2 Rodar `make lint`, `make test` e `.claude/skills/revisar-spec/scripts/check_rules.py --base <commit da proposta>` e verificar saída 0 e sem achados
- [x] 7.3 Anotar em `NOTAS-ATUALIZACAO-README.md` o que a Fase 3b muda e verificar que o arquivo continua fora do commit
