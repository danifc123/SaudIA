# ADR 0004: Abstração de provedor de IA com credencial por profissional

- **Status:** Aceita. Change `ai-foundation`.
- **Evidência:** `openspec/changes/archive/2026-12-13-ai-foundation/design.md` (decisões 1 a 5); `backend/app/shared/ai/`; `backend/app/modules/identity/services/ai_credential_service.py`.

## Contexto

O `AGENTS.md` define que nenhum módulo chama um provedor de IA diretamente, que o provedor é trocável (primeiro: Claude) e que cada profissional informa a sua chave de API, criptografada e fora de log.

## Decisão

- Interface única `AIProvider.generate(AIRequest) -> AIResponse` em `shared/ai/base.py`; o pedido é igual para qualquer provedor.
- Adaptadores com `httpx` direto, sem SDKs: `anthropic`, `gemini`, `openai`, `openai_compatible` (exige `base_url`) e `fake` (recusado em produção), escolhidos por nome em `shared/ai/registry.py`.
- A credencial fica no módulo `identity` (tabela `ai_credentials`, uma por profissional, com RLS). A chave é cifrada com Fernet; só o final mascarado é devolvido. O service `AICredentialService` é a interface pública: devolve só o `AIProvider`, nunca a chave.
- Fora de escopo nesta decisão: streaming, tool use, embeddings e fallback automático entre provedores.

## Consequências

- Trocar de provedor é mudança isolada em `shared/ai`.
- Os adaptadores acompanham APIs externas que mudam; os testes usam HTTP simulado e não exercitam um provedor real (o teste de conexão `POST /api/v1/ai-credential/test` serve para validar com chave real).
- `base_url` do provedor compatível exige validação por causa do risco de SSRF (https, ou http só para loopback e redes privadas).
- Perder a `ENCRYPTION_KEY` obriga o profissional a recadastrar a chave; rotação de chave ficou para a fase de `compliance`.
