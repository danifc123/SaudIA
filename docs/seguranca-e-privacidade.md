# Segurança e privacidade

Dados de saúde são dados pessoais **sensíveis** (LGPD). Este documento separa o que **o código já faz** (verificado na leitura do código de 2026-12-14) do que as regras do projeto (`AGENTS.md`, seção 4) ainda **exigem e o código não entrega**. A suíte do backend (530 testes, unitários e de integração) passou em 2026-12-14, mas onde digo "o código faz", refiro-me ao que li, não a um teste específico que eu tenha conferido caso a caso.

> Esta página é documentação, não uma revisão de segurança. A skill `security-review` e uma segunda revisão independente continuam recomendadas antes de lidar com dado real (regra global do Daniel para auth e dado de usuário).

## O que existe hoje

### Onde os dados ficam

| Dado | Onde | Proteção em repouso (verificado) |
|---|---|---|
| Contas (e-mail, nome, papel) | `users`, PostgreSQL | Senha em argon2id. Sem RLS (necessário para o login) |
| Segredo TOTP | `users.totp_secret_encrypted` | Cifrado com Fernet (`ENCRYPTION_KEY`) |
| Refresh tokens e códigos de recuperação | `refresh_tokens`, `recovery_codes` | Só o hash SHA-256 |
| Chave de API de IA do profissional | `ai_credentials.encrypted_api_key` | Cifrada com Fernet; a API devolve só o final mascarado; nunca vai ao navegador |
| Token OAuth do Drive | `drive_connections.encrypted_refresh_token` | Cifrado com Fernet |
| PDF original do modelo de laudo | `templates.original_encrypted` | Cifrado com Fernet; baixado com `Cache-Control: no-store` |
| Pacientes (nome, nº de identificação, nascimento) | `patients` | **Sem criptografia por coluna.** A proteção prevista é disco criptografado e backup no servidor (design `patients-rls`), não verificável pelo repositório |
| Metadados dos PDFs do Drive | `drive_files` | Só nome, tamanho e data; o conteúdo do arquivo nunca é guardado |

Perder a `ENCRYPTION_KEY` torna ilegíveis os segredos e PDFs cifrados. Não há rotação de chave implementada (o design `ai-foundation` a adia para o `compliance`).

### Isolamento entre profissionais

Duas camadas, ambas no código (detalhes em [arquitetura.md](arquitetura.md)):

1. **Row-Level Security** nas tabelas com `owner_id`, com `FORCE ROW LEVEL SECURITY` e a aplicação operando como o papel `saudia_app` (sem `BYPASSRLS`). Sem profissional definido na transação, nenhuma linha é visível.
2. **Filtro por dono** na aplicação, com o `owner_id` vindo do usuário autenticado, nunca do corpo da requisição. Recurso de outro dono responde `404`, igual ao inexistente.

Limite conhecido (do próprio design): quem controla a conexão com o usuário dono do banco pode sair do papel (`RESET ROLE`). O design propõe, como evolução para produção, um login de banco separado para a aplicação.

### O admin não vê conteúdo clínico

As rotas de pacientes, modelos, Drive, credencial de IA e tarefas usam `require_roles(Role.PROFISSIONAL)`; o admin recebe `403`. O admin gerencia contas em `/api/v1/users` (dados cadastrais e de status).

### Autenticação

- Senha com mínimo de 12 caracteres, hash argon2id; resposta de login igual para conta inexistente, bloqueada, suspensa ou senha errada, com gasto de tempo equivalente (`verify_dummy_password`).
- Bloqueio da conta após falhas (padrão 5 falhas, 15 min).
- **2FA TOTP em todo login**, inclusive admin: o fluxo sempre passa por `mfa_enrollment_required` ou `mfa_required` antes de emitir a sessão. O `AGENTS.md` pede 2FA para profissionais; o código o aplica a todos. 8 códigos de recuperação de uso único, exibidos uma vez.
- Refresh token com rotação e detecção de reuso (reuso revoga a família). Troca ou redefinição de senha revoga sessões.
- O 2FA de um admin só se recupera pela CLI (`python -m app.cli reset-2fa --email ...`).

### Logs sem conteúdo

- Log de acesso (`access_log.py`): método, caminho (sem query string), status e duração.
- Log de segurança (`security_log.py`): evento, resultado e id do usuário; nunca e-mail, senha, token ou código.
- Tarefas (`saudia.jobs`): id, tipo, status e código; erros inesperados registram só o **tipo** da exceção.
- Erros de validação (`422`) não repetem o valor enviado.
- O uvicorn roda com `--no-access-log` (Dockerfile) para não duplicar o log com query string.

Não verifiquei por varredura que nenhum outro `logger` em `backend/app` registra conteúdo; a regra do `AGENTS.md` pede um teste dedicado, e há `tests/unit/test_access_log_privacy.py` e `tests/integration/identity/test_security_log.py` (existência verificada; ambos passaram na execução da suíte completa de 2026-12-14, mas não li o que cada um afirma).

### O que sai do sistema

| Destino | O que é enviado | Observação |
|---|---|---|
| **Provedor de IA** (Anthropic, Gemini, OpenAI ou compatível, com a **chave do próprio profissional**) | Hoje, só na **importação de modelo**: as páginas do PDF do modelo, renderizadas como imagens PNG, mais o prompt de extração | Não há pseudonimização no código. A proteção é a **declaração obrigatória** (`declaration=true`) de que o PDF não contém dado de paciente, registrada em `templates.declared_no_patient_data_at`. O prompt instrui a IA a não copiar valores de exemplo. Ver pendência abaixo |
| **Google** (OAuth e API do Drive, escopo `drive.readonly`) | Credenciais OAuth e consultas de listagem de pastas e de PDFs (campos `id, name, size, modifiedTime`) | Nomes de arquivo podem conter nome de paciente (convenção `Nome do Paciente - 0123.pdf`) e ficam em `drive_files.name`; o conteúdo dos PDFs não é baixado nem guardado hoje |
| Navegador do profissional | Access token (corpo da resposta) e refresh token (cookie `HttpOnly`) | A chave de IA e o hash de senha nunca são devolvidos |

Não existe hoje fluxo que envie **dado de paciente** à IA, porque a geração de laudos (`reports`) não foi implementada.

### Proteções de borda verificadas

- Entradas Pydantic com `extra="forbid"` nos cadastros mínimos; limites de tamanho nos campos.
- Upload de modelo: apenas PDF, até 10 MB e 10 páginas; falhas devolvem mensagem fixa.
- IDs do Drive validados por regex antes de entrar em consultas à API do Google.
- `base_url` do provedor "compatível": só `https`, ou `http` para loopback, nomes internos e IPs privados (mitigação de SSRF descrita no design; não verifiquei se redirecionamentos são bloqueados).
- `state` do OAuth do Drive assinado, com nonce em hash e expiração (`oauth_state.py`).
- Em produção, segredos fracos ou com `change-me` impedem a subida.

## O que as regras exigem e o código ainda não entrega

| Regra (`AGENTS.md`) | Situação verificada |
|---|---|
| Pseudonimização antes de enviar dado à IA | **Não implementada** (sem resultado para "pseudonim" em `backend/app`). Só passa a ser necessária quando a geração de laudos enviar dado de paciente |
| Auditoria de quem acessou o quê (`compliance`) | **Não implementada.** Só os logs técnicos acima |
| Registro de consentimento do paciente | **Não implementado** |
| Exportação dos dados do titular | **Não implementada** |
| Exclusão dos dados do titular | **Parcial:** `DELETE /api/v1/patients/{id}` remove o paciente arquivado. A exclusão coordenada com outros dados (`compliance`) não existe; no Drive, `drive_files.patient_id` vira nulo (`SET NULL`) |
| Revisão humana obrigatória antes de emitir laudo | Sem geração de laudo ainda; não há o que verificar |
| Varredura de dependências e de segredos no CI | **Ausente** no `.github/workflows/ci.yml` (só lint, tipagem, migrações, testes e build). O README já a lista como planejada |
| Rate limiting | Não encontrado |

## Pendências para o Daniel decidir

- [PERGUNTA: o piloto vai usar a importação de modelo com PDFs que podem conter dado de paciente? Hoje a única barreira é a declaração do usuário; não há detecção de dado pessoal no PDF.]
- O `AGENTS.md` pede 2FA "para profissionais" e o código o exige de todos. O design `identity-jwt-2fa` registra isso como decisão do Daniel; sugiro alinhar o texto do `AGENTS.md` (ver [ADR 0005](adr/0005-refresh-token-em-cookie-httponly.md)).
- [PERGUNTA: nomes de arquivo do Drive ficam em `drive_files.name` em texto aberto, e podem conter o nome do paciente. Isso é aceito, ou o nome deve ser cifrado/mascarado?]
- Termos de uso, contrato de tratamento de dados e consentimento seguem como pendência jurídica do `AGENTS.md` (seção 10).

## Regras para quem contribui

- Nunca use dado real de paciente em teste, fixture, exemplo, log ou prompt. Use dados fictícios (ex.: "Maria Exemplo", e-mails em `exemplo.test`).
- Nunca registre texto de laudo, dado de paciente, prompt, token ou chave em log.
- Rota clínica nova: exigir `require_roles(Role.PROFISSIONAL)`, ligar a sessão ao dono com `bind_current_user` e criar a política RLS na migration da tabela.
- Tabela clínica nova: `owner_id`, `ENABLE` e `FORCE ROW LEVEL SECURITY` e política `<tabela>_owner_isolation`, como nas migrations `0003` a `0006`.
- Segredo novo: variável de ambiente documentada em [configuracao.md](configuracao.md); nunca no código nem no `.env.example` com valor real.
