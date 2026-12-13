# Proposal

## Why

O fluxo principal do SaudIA gira em torno do paciente: os arquivos do Drive, o laudo e o rascunho pertencem a um paciente de um profissional. Sem o cadastro de pacientes, as próximas fases (templates, integrações e laudos) não têm a quem associar nada. Ao mesmo tempo, paciente é dado de saúde, dado pessoal sensível, e o AGENTS.md exige isolamento em duas camadas: Row-Level Security no PostgreSQL e filtro pelo profissional logado na aplicação. Fazer o primeiro dado clínico já nascer protegido evita retrofit de segurança, e a identidade da Fase 1 já entrega o profissional autenticado de que o isolamento precisa.

## What Changes

- Novo módulo `patients` no backend (`backend/app/modules/patients/` com `models/`, `schemas/`, `routers/`, `services/`, `repositories/`).
- Cadastro mínimo do paciente, sempre pertencente a um único profissional: nome, número de identificação opcional (o "0123" da convenção de arquivos, para homônimos) e data de nascimento opcional. Sem CPF, sem contato.
- API REST `/api/v1/patients`: criar, listar (com busca por nome e filtro de arquivados), consultar, editar, arquivar, desarquivar e excluir definitivamente (só paciente arquivado).
- Regra de homônimos da convenção de arquivos: o mesmo profissional não pode ter dois pacientes com o mesmo nome e o mesmo número de identificação (incluindo ambos sem número), então o número passa a ser obrigatório na prática só quando o nome se repete.
- Isolamento em duas camadas: RLS no PostgreSQL (política por dono, ativada e forçada na tabela) e filtro por dono em todo acesso do repositório; paciente de outro profissional responde 404, sem revelar que existe.
- A aplicação passa a acessar o banco como um papel sem privilégio de superusuário (`saudia_app`), pois superusuário ignora RLS. O contexto do profissional logado é entregue ao banco a cada transação, e sem contexto o banco não devolve nenhuma linha.
- Rotas de pacientes exigem o papel profissional, o que mantém o admin fora do conteúdo clínico.
- Migração `0003`: papel `saudia_app` e seus privilégios, tabela `patients`, índices, RLS e política.
- Pontos compartilhados em `backend/app/shared/` (ligação do usuário atual à sessão do banco), criados só porque esta mudança precisa deles.

### Fora de escopo

- Arquivos do paciente, Google Drive e a lista de "não identificados" (módulo `integrations`).
- Laudos, templates e qualquer conteúdo clínico além do cadastro.
- Exportação dos dados do titular, registro de consentimento e trilha de auditoria de acesso (módulo `compliance`, fase própria). Aqui só existe a exclusão definitiva pedida pelo profissional.
- Vínculo de registros entre profissionais da clínica (fase futura, com consentimento explícito).
- Telas do frontend (mudança própria, usando a `libPersonal`).
- CPF, telefone, e-mail ou endereço do paciente.
- Criptografia de colunas do paciente (decisão de infraestrutura: disco criptografado no servidor, ver design).

## Capabilities

### New Capabilities

- `patient-records`: cadastro, consulta, edição, arquivamento e exclusão de pacientes de um profissional, com a regra de homônimos.
- `patient-data-isolation`: isolamento dos registros de paciente entre profissionais por RLS no banco e por filtro na aplicação, incluindo a exclusão do admin.

### Modified Capabilities

Nenhuma. O requisito "Admin sem acesso a conteúdo clínico" de `role-based-access` já vale e agora passa a ser exercido por uma rota real, sem mudar o comportamento especificado.

## Impact

- **Módulos afetados:** `patients` (novo). `shared/` ganha a ligação do usuário atual ao banco. `identity` é consumido só pela interface pública de autorização (`require_roles`), sem acesso às suas tabelas ou repositórios; a única ligação com o módulo é a chave estrangeira `owner_id` para `users.id`, uma restrição de esquema sem consulta entre módulos (ver design).
- **Impacto LGPD/privacidade:** é o primeiro dado de saúde sensível do sistema. Nome e data de nascimento do paciente só são visíveis ao profissional dono, protegidos pelo banco (RLS) e pela aplicação. Nenhum dado de paciente pode aparecer em log, inclusive o termo de busca. A exclusão definitiva atende o direito de exclusão do titular; exportação e consentimento ficam no `compliance`. Testes só com dados fictícios.
- **Segurança do banco:** o acesso da aplicação deixa de ser feito pelo dono/superusuário das tabelas; toda transação roda como `saudia_app`. Migrações continuam rodando com o usuário dono.
- **Código novo:** `backend/app/modules/patients/`, `backend/app/shared/` (RLS), migração `0003`, testes unitários e de integração (incluindo isolamento por RLS com PostgreSQL real).
- **APIs:** rotas REST em `/api/v1/patients`. Sem mudança de contrato nas rotas existentes.
- **Operação:** CI e ambiente local já usam um PostgreSQL com permissão para criar papéis; em nuvem gerenciada, o usuário das migrações precisa poder criar o papel `saudia_app`.
