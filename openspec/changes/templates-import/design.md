# Design

## Context

Veja `proposal.md` (Why). A Fase 3a entregou: `shared/ai` (interface `AIProvider`, anexos como `AIAttachment`, adaptadores que já aceitam imagem), `AICredentialService(...).provider()` no `identity`, a fila `shared/jobs` (`JobService.enqueue`, `JobRunner`, executores sob a RLS do dono) e o padrão de RLS por dono. Padrões a repetir: repository filtra por dono, 404 idêntico ao inexistente, service levanta erros de domínio, router monta o service ligando o profissional ao banco (`bind_current_user`). O runner desfaz (savepoint) o que o executor gravou quando ele levanta erro, e conclui a tarefa quando o executor retorna.

## Goals / Non-Goals

**Goals:**
- Importar o PDF do modelo e obter uma estrutura JSON validada, sempre em segundo plano e com a IA do próprio profissional.
- Proteger o PDF original (criptografado, só do dono, apagável) e não deixar conteúdo vazar para log, fila ou erro.
- Estrutura única e versionada, pronta para o editor e a geração de laudos.

**Non-Goals:**
- Geração de laudo, editor, exportação, imagem do logo, detecção automática de dado de paciente e histórico de versões do modelo.

## Decisions

**1. Módulo `templates` com a estrutura padrão.** Tabela `templates`: `id`, `owner_id` (FK `users`, CASCADE), `name`, `status` (`importing|review|confirmed|failed`, com CHECK), `content` JSONB nulo, `original_encrypted` bytea nulo, `page_count`, `declared_no_patient_data_at` (obrigatório), `import_job_id` nulo (sem FK, só referência), `error_code`, `confirmed_at`, timestamps. Índice único `(owner_id, lower(name))`. RLS `ENABLE`+`FORCE` com a política por dono da 0003 e migração 0005. O nome do arquivo enviado nunca é guardado (evita nome de paciente no arquivo e problemas de caminho).

**2. Estrutura em Pydantic v2, versionada.** `TemplateStructure` com `schema_version: Literal[1]`, `page` (tamanho, orientação, margens), `styles` (fontes e cores nomeadas), `blocks` (união discriminada por `type`: `heading`, `text`, `table`, `image`, `divider`) e `fields`. Validadores de modelo garantem: ids de bloco únicos, referências a campos existentes, campo fixo com `value`, campo variável com `instruction` e **sem** `value` (descarta valor de exemplo), e limites (200 blocos, 100 campos, 5000 caracteres por texto). A estrutura é gravada com `model_dump(mode="json")` e relida com `model_validate`. *Alternativa:* guardar JSON livre e validar só no uso: rejeitada, porque a IA erra o formato e o erro só apareceria na geração do laudo.

**3. Estados e transições no service.** `importing → review` (extração ok) ou `failed`; `review → confirmed`; edição em `review|confirmed` grava e força `review`; `reimport` (de qualquer estado com original) volta a `importing`; `failed` e `importing` não aceitam edição nem confirmação (409). Reimportar mantém a estrutura anterior até ser substituída. A edição envia a estrutura completa (`content`) e/ou o `name`; a API é `PATCH` parcial no nível desses dois campos.

**4. Cruzamento de módulos só por interface pública.** O service de `templates` pede ao `identity` um `AICredentialService.exists()` (método novo e público) para exigir a credencial antes de aceitar a importação, e usa `JobService` do `shared/jobs` para enfileirar. Nunca toca a tabela de credenciais. O executor usa `AICredentialService.provider()` dentro da tarefa.

**5. Executor `template.import` e o contrato com o runner.** Como o runner desfaz as gravações do executor quando ele levanta erro, o executor trata assim: (a) sucesso: grava a estrutura, `status=review`, retorna resultado; (b) erro repetível (`AIRateLimitError`, `AIUnavailableError`, `AITimeoutError`, resposta inválida) com tentativas restantes: levanta `RetryableJobError` (nada fica gravado e o modelo continua `importing`); (c) erro permanente ou última tentativa: **grava** `status=failed` + `error_code` e retorna normalmente (a tarefa conclui, o modelo registra a falha). Códigos (os mesmos de `shared/ai`): `ai_invalid_key`, `ai_rate_limit`, `ai_unavailable`, `ai_timeout`, `ai_invalid_response`, `pdf_unreadable`, `credential_missing`. O payload da tarefa tem só `template_id`; o executor carrega o modelo sob a RLS do dono. O registro acontece em `app/worker.py` (raiz de composição), que chama a função de registro do módulo `templates`, sem o `shared` importar módulos.

**6. PDF vira imagens com `pypdfium2` (+ Pillow).** O worker renderiza cada página em PNG (escala ~1,4, máximo 10 páginas) e envia como `AIAttachment` ao provedor. Imagens funcionam em qualquer provedor com visão (Claude, OpenAI, Gemini e compatíveis) e dispensam o suporte a PDF nativo de cada API. `pypdfium2` tem licença permissiva (Apache/BSD). *Alternativas:* enviar o PDF direto (cada provedor trata de um jeito e Ollama não aceita); PyMuPDF (licença AGPL, incompatível com um SaaS fechado); extração de texto (perde layout, fontes e cores, que é o objetivo). Confirmar a API de renderização na documentação ao implementar.

**7. Validação do upload na requisição, renderização só no worker.** A rota lê o arquivo em blocos, recusa acima de 10 MB, confere o cabeçalho `%PDF-` e conta as páginas abrindo o documento (sem renderizar); protegido, corrompido ou acima de 10 páginas vira 422. A extensão e o `content-type` informados não contam. Requer `python-multipart` para o `multipart/form-data`.

**8. Prompt de extração.** O módulo `templates` monta as instruções em português: descrever o layout das imagens, devolver apenas JSON no formato da estrutura (inclui o JSON Schema gerado pelo Pydantic), marcar como variável tudo o que parecer dado de pessoa (nome, data de nascimento, resultados, observações), nunca copiar valores de exemplo nos campos variáveis e responder somente com o JSON. A resposta passa por `TemplateStructure`; falha de validação conta como `ai_invalid_response` (repetível). Prompt e resposta não são registrados.

**9. PDF original criptografado como bytes.** `shared/crypto` ganha `encrypt_bytes`/`decrypt_bytes` (Fernet direto sobre bytes, sem base64 extra), gravados em `bytea`. O download descriptografa na hora e responde `application/pdf` com cabeçalho `Content-Disposition` fixo (nome derivado do id, nunca do arquivo enviado) e `Cache-Control: no-store`. Apagar o original zera a coluna e mantém o modelo.

**10. API REST.** Sob `/api/v1/templates`, só profissional: `POST` (multipart: `file`, `name`, `declaration`; 202 com ids do modelo e da tarefa), `GET` (lista, filtro `status`, paginação), `GET /{id}`, `PATCH /{id}`, `POST /{id}/confirm`, `POST /{id}/reimport`, `GET /{id}/original`, `DELETE /{id}/original`, `DELETE /{id}`. As respostas nunca incluem o original (só `has_original` e `page_count`) nem mensagem livre de erro (só `error_code`). Modelo de outro dono: 404 idêntico ao inexistente.

**11. Logs.** Logger `saudia.templates` com evento, `template_id`, estado e código. Nenhum campo recebe texto do PDF, imagem, prompt, estrutura ou resposta; testes com strings reconhecíveis cobrem sucesso e falha.

## Risks / Trade-offs

- [Processar PDF não confiável com biblioteca nativa] → renderização só no worker, limites de tamanho e de páginas, dependência fixada com varredura de vulnerabilidades no CI; contagem de páginas na requisição é leve e sem render.
- [A IA erra ou inventa estrutura] → validação estrita, limites, revisão e confirmação obrigatórias pelo profissional antes de qualquer uso.
- [PDF com dado de paciente enviado por engano] → declaração explícita registrada com data, original criptografado e apagável a qualquer momento, página enviada apenas à IA do próprio profissional; sem detecção automática nesta fase.
- [Custo de IA por página] → máximo de 10 páginas e reimportação sempre manual.
- [Provedor sem visão] → a importação falha com `ai_invalid_response`; o teste de conexão da 3a não detecta falta de visão. Aceito no MVP (os provedores principais têm visão).
- [Falha tardia deixa modelo em `importing`] → recuperação de reserva vencida da fila e estado final garantido na última tentativa.

## Migration Plan

Migração 0005 cria `templates`, índice único, CHECK de estado e RLS. `downgrade` remove a tabela e a política. Nenhum dado existente muda. O worker precisa ser reiniciado para registrar o novo executor; a imagem do backend é reconstruída (novas dependências). Reverter: `alembic downgrade 0004` e reverter o código.

## Open Questions

- Limites iniciais (10 MB, 10 páginas, 200 blocos, 100 campos) ficam como constantes do módulo; mover para configuração só se o uso real pedir.
