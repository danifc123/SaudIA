# ADR 0001: Monólito modular em camadas

- **Status:** Aceita. Definida em `AGENTS.md` (seção 3) e aplicada no código.
- **Evidência:** `AGENTS.md` seção 3; `backend/app/main.py`; `openspec/changes/archive/2026-12-13-fundacao-do-projeto/design.md`.

## Contexto

O SaudIA começou com poucos profissionais (piloto com uma terapeuta ocupacional) e uma equipe pequena. O produto tem áreas distintas (identidade, pacientes, modelos de laudo, integrações, laudos) que precisam de fronteiras claras, mas não de implantação independente.

## Decisão

Um único backend FastAPI dividido em módulos (`backend/app/modules/<modulo>/`), cada um com `models/`, `schemas/`, `routers/`, `services/` e `repositories/`. O `repository` isola o acesso a dados e o service não consulta o banco. Módulos conversam só por interfaces públicas (services); nunca acessam tabelas ou repositories de outro módulo. Código transversal fica em `shared/`. Não criar microserviços nem camadas "por precaução". O processo `worker` roda o mesmo código.

## Consequências

- Uma única unidade de implantação e um único banco, simples de operar e testar.
- As fronteiras entre módulos são uma convenção: não há verificação automática delas no CI (inferido; não encontrei lint de dependência).
- Tirar um módulo para um serviço próprio no futuro exigirá trocar chamadas de service por chamadas remotas.
- A pasta de um módulo só é criada quando necessário; `compliance`, `organizations` e `reports` ainda não existem (ver [arquitetura.md](../arquitetura.md)).
