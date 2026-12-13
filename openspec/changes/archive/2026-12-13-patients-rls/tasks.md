# Tasks

Convenção: em cada tarefa de código, escrever primeiro o teste que falha (Red), implementar o mínimo (Green) e refatorar. Testes no padrão AAA, com nomes explícitos e somente dados fictícios (e-mails em `exemplo.test`, pacientes como "Maria Fictícia"). Antes de usar cada recurso novo de biblioteca (eventos do SQLAlchemy, políticas do PostgreSQL), confirmar a API atual na documentação.

## 1. Papel da aplicação, tabela e RLS (migração 0003)

- [x] 1.1 Teste de integração `deveria_criar_papel_da_aplicacao_sem_superusuario_nem_bypass_de_rls_ao_aplicar_a_migracao_0003`, ver falhar, criar a migração com o papel `saudia_app` (idempotente), os privilégios nas tabelas existentes e `ALTER DEFAULT PRIVILEGES`; verificar com `make migrate`
- [x] 1.2 Teste `deveria_criar_a_tabela_de_pacientes_com_rls_ativada_e_forcada_e_a_politica_por_dono`, ver falhar, acrescentar tabela, índices (incluindo o índice único de homônimos), `ENABLE`/`FORCE ROW LEVEL SECURITY` e a política; verificar que a migração é reversível (`downgrade`) e idempotente
- [x] 1.3 Teste `deveria_manter_os_modelos_equivalentes_ao_esquema_migrado` já existente estendido ao modelo de paciente, ver falhar, criar `modules/patients/models/patient.py`; verificar que não há diferença entre modelos e esquema

## 2. Contexto do profissional no banco (`shared/rls.py`)

- [x] 2.1 Teste de integração `deveria_executar_a_sessao_da_aplicacao_com_o_papel_saudia_app`, ver falhar, implementar o evento `after_begin` na fábrica de sessões (`SET LOCAL ROLE`); verificar que `current_user` é `saudia_app` e que não é superusuário
- [x] 2.2 Testes `deveria_aplicar_o_contexto_do_profissional_na_transacao` e `deveria_reaplicar_o_contexto_apos_commit`, ver falhar, implementar `bind_current_user` com `session.info` e `set_config(..., true)`; verificar que passam
- [x] 2.3 Fixture de integração que abre a sessão de teste como `saudia_app` com o contexto de um profissional (transação com rollback), usada pelos testes de RLS e de repositório; verificar que não deixa dados no banco

## 3. Isolamento por RLS (testes no banco)

- [x] 3.1 Teste `deveria_recusar_leitura_de_pacientes_de_outro_profissional_mesmo_sem_filtro_na_consulta`, ver falhar, ajustar a política se necessário; verificar que só as linhas do dono aparecem
- [x] 3.2 Testes `deveria_recusar_insercao_de_paciente_em_nome_de_outro_dono` e `deveria_nao_alterar_nem_excluir_pacientes_de_outro_dono_em_comando_sem_filtro`, ver falhar e passar; verificar que o banco recusa ou não afeta nenhuma linha de outro dono
- [x] 3.3 Testes `deveria_nao_devolver_pacientes_quando_nao_houver_contexto_de_profissional` e `deveria_recusar_desligar_a_seguranca_por_linha`, ver falhar e passar; verificar a falha fechada

## 4. Repositório e service de pacientes

- [x] 4.1 Testes de integração do repositório (`deveria_criar_e_buscar_paciente_do_proprio_dono`, `deveria_filtrar_por_dono_mesmo_com_a_rls_fora_do_caminho`, `deveria_recusar_homonimo_com_mesmo_numero_ou_ambos_sem_numero_ignorando_caixa_e_espacos`, `deveria_aceitar_o_mesmo_nome_em_donos_diferentes`), ver falhar, implementar `repositories/patient_repository.py`; verificar que passam
- [x] 4.2 Testes `deveria_listar_ordenado_por_nome_com_busca_sem_diferenciar_caixa_e_escapando_curingas`, `deveria_ocultar_arquivados_por_padrao_e_incluir_quando_pedido` e `deveria_respeitar_limite_e_deslocamento`, ver falhar, implementar listagem; verificar que passam
- [x] 4.3 Testes unitários do service (`deveria_normalizar_o_nome`, `deveria_recusar_nome_em_branco`, `deveria_recusar_data_de_nascimento_futura`, `deveria_retornar_nao_encontrado_para_paciente_de_outro_dono`), ver falhar, implementar `services/patient_service.py` com relógio injetável; verificar que passam
- [x] 4.4 Testes do service para arquivar, desarquivar e excluir (`deveria_recusar_exclusao_de_paciente_ativo`, `deveria_excluir_definitivamente_paciente_arquivado`), ver falhar, implementar; verificar que passam

## 5. API REST de pacientes

- [x] 5.1 Testes HTTP `deveria_criar_paciente_com_dados_minimos_sem_expor_o_dono`, `deveria_retornar_422_com_nome_em_branco_data_futura_ou_campo_extra` e `deveria_retornar_409_com_homonimo`, ver falhar, implementar `schemas/` (com `extra="forbid"`), `routers/patients.py` e o registro em `main.py`; verificar que passam
- [x] 5.2 Testes HTTP de consulta e listagem (`deveria_listar_somente_os_pacientes_do_profissional_logado`, `deveria_buscar_por_parte_do_nome`, `deveria_consultar_paciente_proprio`), ver falhar, implementar a dependência que liga o profissional logado ao banco (`require_roles(Role.PROFISSIONAL)` + `bind_current_user`); verificar que passam
- [x] 5.3 Testes HTTP de edição, arquivamento, desarquivamento e exclusão (`deveria_retornar_409_ao_renomear_para_um_homonimo`, `deveria_recusar_troca_de_dono_na_edicao`, `deveria_retornar_409_ao_excluir_paciente_ativo`, `deveria_retornar_204_ao_excluir_paciente_arquivado`), ver falhar, implementar; verificar que passam

## 6. Isolamento ponta a ponta e acesso

- [x] 6.1 Teste HTTP `deveria_retornar_404_identico_ao_inexistente_quando_outro_profissional_consultar_editar_arquivar_ou_excluir`, ver falhar e passar; verificar que os dados de A não mudam
- [x] 6.2 Teste HTTP `deveria_manter_registros_independentes_quando_dois_profissionais_atendem_a_mesma_pessoa`, ver falhar e passar; verificar listagens independentes
- [x] 6.3 Testes `deveria_retornar_403_quando_admin_chamar_qualquer_rota_de_pacientes`, `deveria_retornar_401_sem_token` e `deveria_retornar_401_quando_conta_estiver_suspensa`, ver falhar e passar; verificar que nenhuma rota de pacientes escapa da varredura de rotas protegidas
- [x] 6.4 Teste `deveria_nao_registrar_nome_nem_termo_de_busca_nos_logs` com `caplog` (busca, criação e exclusão), ver falhar se necessário, ajustar logs; verificar que nenhum dado de paciente aparece

## 7. Verificação final

- [x] 7.1 Rodar a suíte completa e confirmar que os testes de identidade continuam verdes com a aplicação operando como `saudia_app`; corrigir qualquer privilégio faltante
- [x] 7.2 Rodar `make lint` e `make test` completos e registrar os resultados reais, incluindo falhas
- [x] 7.3 Rodar `openspec validate patients-rls --strict` e verificar que passa
- [x] 7.4 Anotar em `NOTAS-ATUALIZACAO-README.md` o que mudou para a atualização final do README (módulo `patients`, RLS e papel `saudia_app`, API de pacientes), e verificar que o arquivo continua fora do Git
