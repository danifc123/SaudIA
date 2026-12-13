# Tasks

Convenção: em cada tarefa de código, escrever primeiro o teste que falha (Red), implementar o mínimo (Green) e refatorar. Testes no padrão AAA, com nomes explícitos e somente dados fictícios (e-mails em `exemplo.test`). Antes de usar cada biblioteca nova, confirmar a API atual na documentação.

## 1. Dependências e configuração

- [x] 1.1 Adicionar `argon2-cffi`, `PyJWT`, `pyotp` e `cryptography` ao `backend/pyproject.toml` e reinstalar; verificar com `pip install -e ".[dev]"` e `mypy` sem novos erros de importação
- [x] 1.2 Teste `deveria_falhar_na_inicializacao_quando_jwt_secret_estiver_ausente`, ver falhar, acrescentar `jwt_secret`, `encryption_key` e os tempos de token em `app/config.py`; verificar que a mensagem cita só o nome da variável
- [x] 1.3 Teste `deveria_recusar_segredo_de_exemplo_quando_ambiente_for_producao`, ver falhar, implementar a validação; verificar com `pytest backend/tests/unit`
- [x] 1.4 Atualizar `.env.example` com as variáveis novas (valores de exemplo não secretos) e o `.env` local; verificar que `docker compose config -q` passa e que o `.env.example` não contém segredo real

## 2. Segurança compartilhada (`shared/`)

- [x] 2.1 Teste `deveria_aceitar_a_senha_correta_e_recusar_a_errada_quando_verificar_hash`, ver falhar, implementar `shared/security.py` (argon2id); verificar que o hash não contém a senha
- [x] 2.2 Teste `deveria_recusar_senha_com_menos_de_12_caracteres`, ver falhar, implementar a política; verificar que passa
- [x] 2.3 Testes de JWT (`deveria_validar_access_token_valido`, `deveria_recusar_token_expirado`, `deveria_recusar_token_adulterado`, `deveria_recusar_token_de_outro_tipo`), ver falhar, implementar emissão e validação com relógio injetável; verificar que passam
- [x] 2.4 Teste `deveria_gerar_token_opaco_unico_e_guardar_apenas_o_hash`, ver falhar, implementar geração e hash SHA-256; verificar que passa
- [x] 2.5 Teste `deveria_recuperar_o_texto_original_quando_descriptografar_com_a_mesma_chave` e `deveria_falhar_com_chave_diferente`, ver falhar, implementar `shared/crypto.py` (Fernet); verificar que passam

## 3. Banco e repositórios do módulo `identity`

- [x] 3.1 Teste de integração `deveria_criar_tabelas_de_identidade_ao_aplicar_a_migracao_0002` (e idempotência), ver falhar, criar a migração com `users`, `refresh_tokens` e `recovery_codes`; verificar com `make migrate`
- [x] 3.2 Criar a estrutura `backend/app/modules/identity/` (`models/`, `schemas/`, `routers/`, `services/`, `repositories/`) apenas com os arquivos necessários e os modelos SQLAlchemy; verificar que o mypy passa e que a migração bate com os modelos
- [x] 3.3 Teste de integração `deveria_recusar_email_duplicado_ignorando_maiusculas_e_minusculas`, ver falhar, implementar o repositório de usuários; verificar que passa com PostgreSQL real
- [x] 3.4 Testes de integração do repositório de refresh tokens (`deveria_revogar_toda_a_familia_quando_token_trocado_for_reutilizado`) e de recovery codes, ver falhar, implementar; verificar que passam

## 4. Login e sessão

- [x] 4.1 Testes `deveria_exigir_o_segundo_fator_sem_emitir_tokens_quando_credenciais_forem_validas` e `deveria_emitir_access_e_refresh_com_cookie_httponly_e_samesite_strict_pelo_service_de_sessao`, ver falhar, implementar o service e o router `POST /api/v1/auth/login`; verificar que passam (os testes seguintes obtêm sessão pela fixture que usa o service de sessão, pois o HTTP só emite tokens após o 2FA, no grupo 5)
- [x] 4.2 Testes `deveria_retornar_401_generico_quando_senha_estiver_incorreta`, `...quando_email_nao_existir` (mesma resposta e formato) e `...quando_conta_estiver_suspensa`, ver falhar, implementar; verificar que passam
- [x] 4.3 Teste `deveria_bloquear_a_conta_apos_cinco_falhas_consecutivas` e `deveria_zerar_o_contador_apos_login_bem_sucedido`, ver falhar, implementar o bloqueio; verificar que a resposta de bloqueio é idêntica à de credencial inválida
- [x] 4.4 Teste `deveria_recusar_access_token_de_conta_suspensa_apos_a_emissao`, ver falhar, implementar a dependência `get_current_user`; verificar que passa
- [x] 4.5 Testes de refresh (`deveria_trocar_o_refresh_token_a_cada_uso`, `deveria_revogar_a_sessao_quando_refresh_token_for_reutilizado`, cookie `Secure` em produção), ver falhar, implementar `POST /api/v1/auth/refresh`; verificar que passam
- [x] 4.6 Teste `deveria_revogar_o_refresh_token_no_logout`, ver falhar, implementar `POST /api/v1/auth/logout`; verificar que o token não funciona mais

## 5. Desafios de troca de senha e 2FA

- [x] 5.1 Teste `deveria_exigir_troca_de_senha_sem_emitir_tokens_no_primeiro_login`, ver falhar, implementar o desafio e `POST /api/v1/auth/password/change-required`; verificar que nenhum access nem refresh token sai antes da troca
- [x] 5.2 Testes `deveria_exigir_cadastro_do_2fa_quando_profissional_sem_2fa_fizer_login` e `deveria_exigir_cadastro_do_2fa_quando_admin_sem_2fa_fizer_login`, ver falhar, implementar o desafio de cadastro; verificar que a resposta traz só o token temporário
- [x] 5.3 Teste `deveria_ativar_o_2fa_e_exibir_codigos_de_recuperacao_uma_unica_vez_quando_codigo_for_valido`, ver falhar, implementar `POST /api/v1/auth/2fa/enroll` e `/2fa/confirm` (segredo criptografado, URI de QR code); verificar que o segredo não aparece em texto aberto no banco
- [x] 5.4 Testes `deveria_recusar_codigo_totp_incorreto_no_cadastro` e `deveria_manter_o_2fa_inativo_apos_falha`, ver falhar, implementar; verificar que passam
- [x] 5.5 Testes `deveria_concluir_o_login_quando_profissional_enviar_codigo_totp_valido` e `deveria_concluir_o_login_quando_admin_enviar_codigo_totp_valido`, ver falhar, implementar `POST /api/v1/auth/login/2fa` com relógio injetado; verificar que passa
- [x] 5.6 Testes `deveria_recusar_codigo_totp_ja_utilizado`, `deveria_recusar_token_temporario_expirado` e `deveria_bloquear_apos_cinco_codigos_incorretos`, ver falhar, implementar; verificar que passam
- [x] 5.7 Testes de recuperação (`deveria_concluir_o_login_com_codigo_de_recuperacao_valido`, `deveria_recusar_codigo_de_recuperacao_reutilizado`), ver falhar, implementar; verificar que passam

## 6. Papéis e autorização

- [x] 6.1 Teste `deveria_retornar_401_em_rota_protegida_sem_token_e_manter_publicas_saude_e_login`, ver falhar, aplicar autenticação por padrão; verificar que `/health` continua aberto
- [x] 6.2 Testes `deveria_aceitar_admin_em_rota_de_admin` e `deveria_retornar_403_quando_profissional_chamar_rota_de_admin`, ver falhar, implementar `require_roles`; verificar que passam
- [x] 6.3 Testes `deveria_retornar_403_quando_admin_chamar_rota_clinica` e `deveria_aceitar_profissional_em_rota_clinica`, usando uma rota fictícia só de teste, ver falhar e passar; verificar que o admin é excluído
- [x] 6.4 Teste `deveria_recusar_a_troca_do_proprio_papel`, ver falhar, garantir que nenhum schema aceita `role` em rotas do usuário; verificar que passa

## 7. Gestão de contas

- [x] 7.1 Testes do comando `create-admin` (`deveria_criar_admin_com_senha_somente_em_hash`, `...falhar_quando_email_existir`, `...falhar_com_senha_curta`), ver falhar, implementar `app/cli.py` com senha por `getpass`; verificar que passam
- [x] 7.2 Teste `deveria_criar_profissional_quando_admin_enviar_dados_validos` (resposta sem senha nem hash, conta marcada para troca de senha e 2FA) e `deveria_retornar_409_com_email_duplicado`, ver falhar, implementar `POST /api/v1/users`; verificar que passam
- [x] 7.3 Teste `deveria_retornar_403_quando_profissional_criar_conta`, ver falhar e passar; verificar que passa
- [x] 7.4 Testes de suspensão e reativação (`deveria_revogar_sessoes_ao_suspender`, `deveria_retornar_409_quando_admin_suspender_a_si_mesmo`), ver falhar, implementar `POST /api/v1/users/{id}/suspend` e `/reactivate`; verificar que passam
- [x] 7.5 Testes de redefinição (`deveria_invalidar_senha_antiga_e_sessoes_ao_redefinir_senha`, `deveria_exigir_novo_cadastro_ao_redefinir_2fa`), ver falhar, implementar; verificar que passam
- [x] 7.6 Teste `deveria_listar_contas_sem_hash_segredo_ou_tokens`, ver falhar, implementar `GET /api/v1/users`; verificar que o schema da resposta só tem os campos previstos
- [x] 7.7 Testes `deveria_trocar_a_propria_senha_e_revogar_outras_sessoes` e `deveria_retornar_401_com_senha_atual_incorreta`, ver falhar, implementar; verificar que passam
- [x] 7.8 Testes do comando `reset-2fa` (`deveria_invalidar_o_2fa_e_revogar_sessoes_do_admin_pelo_cli`, `deveria_falhar_quando_email_nao_existir`), ver falhar, implementar em `app/cli.py`; verificar que o admin precisa cadastrar o 2FA de novo no login seguinte

## 8. Logs e verificação transversal

- [x] 8.1 Testes de log com `caplog` (`deveria_registrar_login_sem_senha_nem_tokens`, `...2fa_sem_codigo_nem_segredo`, `...refresh_sem_token`), ver falhar se necessário e implementar o logger `saudia.security`; verificar que nenhum valor sensível aparece
- [x] 8.2 Teste de integração do fluxo completo de um profissional (criação pelo admin, troca de senha, cadastro do 2FA, login, refresh e logout) com PostgreSQL real; verificar que passa de ponta a ponta
- [x] 8.3 Rodar `make lint` e `make test` completos e registrar os resultados reais, incluindo falhas
- [x] 8.4 Rodar `openspec validate identity-jwt-2fa --strict` e verificar que passa
- [x] 8.5 Anotar em `NOTAS-ATUALIZACAO-README.md` o que mudou para a atualização final do README, e verificar que o arquivo continua fora do Git

## Workflow follow-up

- Mostrar o diff ao Daniel e commitar em `dev` com Conventional Commits em inglês, um commit por grupo lógico.
- Executar o verify da mudança e arquivá-la com o archive depois da aprovação.
- Documentar o procedimento de recuperação do admin (`reset-2fa`) antes de dados reais.
