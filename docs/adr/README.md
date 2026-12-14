# Decisões de arquitetura (ADR)

Registros curtos (contexto, decisão, consequências) das decisões estruturais do SaudIA. Foram escritos **retroativamente**, a partir do `AGENTS.md`, dos `design.md` das changes arquivadas em `openspec/changes/archive/` e do código. Cada ADR cita a evidência. O texto de "Status" indica se a decisão já foi confirmada pelo Daniel.

| # | Decisão | Status |
|---|---|---|
| [0001](0001-monolito-modular.md) | Monólito modular em camadas | Aceita (definida no `AGENTS.md`) |
| [0002](0002-fila-de-tarefas-em-tabela-postgresql.md) | Fila de tarefas em tabela do PostgreSQL | Aceita (definida no `AGENTS.md`) |
| [0003](0003-rls-com-papel-saudia-app.md) | Isolamento por RLS com o papel `saudia_app` | Aceita (change `patients-rls`) |
| [0004](0004-abstracao-shared-ai.md) | Abstração de provedor de IA com credencial por profissional | Aceita (change `ai-foundation`) |
| [0005](0005-refresh-token-em-cookie-httponly.md) | Login em etapas, 2FA para todos e refresh token em cookie | Aceita (change `identity-jwt-2fa`) |

Novo ADR: copie o formato dos existentes e numere em sequência.
