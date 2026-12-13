# Proposal

## Why

O SaudIA depende de IA em dois momentos (importar o modelo de laudo e gerar o rascunho), mas ainda não existe a base que permite chamar um provedor com segurança. O Daniel ainda não tem um provedor de IA definido e o sistema deve aceitar qualquer um, com a chave de cada profissional. Também é preciso uma fila para tarefas pesadas, que nunca devem rodar dentro da requisição. Esta base precisa existir antes do módulo `templates` (Fase 3b), que será construído em cima dela.

## What Changes

- Nova interface de provedor de IA em `shared/ai`, com contrato único (texto e entrada visual/PDF, saída de texto ou JSON), erros padronizados e um registro que escolhe o adaptador pelo nome do provedor.
- Adaptadores para **Claude (Anthropic)**, **OpenAI**, **Google Gemini** e um adaptador **compatível com OpenAI com `base_url` própria** (cobre Ollama, OpenRouter, Groq e similares), mais um provedor falso para testes.
- Credencial de IA por profissional (provedor, modelo, `base_url` opcional e chave de API): a chave é criptografada no banco com Fernet, nunca volta ao navegador (só um sufixo mascarado) e nunca aparece em log. Isolada por RLS e filtro por dono, como em pacientes.
- Endpoints REST para o profissional cadastrar, consultar (sem a chave), trocar e remover a própria credencial, e testar a conexão com o provedor.
- Fila de tarefas em tabela PostgreSQL com reserva segura entre workers, tentativas com limite, estados e resultado, mais um processo `worker` no `docker-compose`.
- Migração 0004 com as tabelas de credencial e de tarefas, ambas com RLS por dono.
- Testes: contrato dos adaptadores com HTTP simulado (sem chave real), ausência de chave em log e resposta, isolamento por RLS e comportamento da fila.

## Capabilities

### New Capabilities
- `ai-provider-abstraction`: interface única de provedor de IA em `shared/ai`, registro/fábrica, adaptadores (Claude, OpenAI, Gemini, compatível com OpenAI) e provedor falso para testes, com erros padronizados e sem registrar conteúdo.
- `ai-credentials`: credencial de IA por profissional, com chave criptografada, mascarada nas respostas, isolada por RLS, e teste de conexão.
- `background-jobs`: fila de tarefas em PostgreSQL e worker, com reserva sem duplicidade, tentativas, estados e isolamento por dono.

### Modified Capabilities
<!-- Nenhuma: nenhum requisito de spec existente muda. -->

## Impact

- **Módulos afetados:** `identity` (credencial de IA do profissional, exposta por service público; o módulo já cuida de contas e segredos), `shared/ai` (novo), `shared/jobs` (novo), `shared/crypto` (reutilizado sem mudança). Nenhum módulo clínico é tocado.
- **API:** novos endpoints sob `/api/v1` para a credencial de IA do profissional; o admin não tem acesso (a chave é do profissional).
- **Banco:** migração 0004 com `ai_credentials` e `jobs`, ambas com RLS (`ENABLE` + `FORCE`) e política por dono.
- **Infra:** novo serviço `worker` no `docker-compose.yml`; novas dependências HTTP para os provedores (cliente HTTP assíncrono ou síncrono já usado no projeto, sem SDKs pesados por provedor, a decidir no design).
- **LGPD/privacidade:** a chave de API é segredo do profissional e fica criptografada em repouso, nunca vai ao navegador nem a log. Esta fase **não envia dado de paciente a nenhum provedor**: a pseudonimização e o envio de conteúdo clínico ficam para as fases que usam a IA (3b e `reports`). Logs registram só evento, provedor e resultado, nunca prompt, resposta ou chave. O payload das tarefas na fila não pode conter dado clínico em texto claro nesta fase.

## Fora do escopo

- Módulo `templates`, importação de PDF e extração de template (Fase 3b).
- Pseudonimização de dados de paciente e geração de laudo (fase `reports`).
- Interface de tela para cadastrar a chave (frontend, depende da `libPersonal`).
- Estimativa de custo, limite de uso por profissional e painel de consumo.
- Chave de IA global da plataforma ou do admin: cada profissional usa a sua.
- Redis, novos brokers e agendamento recorrente (cron) de tarefas.
- Chamadas reais a provedores em testes automatizados (só HTTP simulado).
