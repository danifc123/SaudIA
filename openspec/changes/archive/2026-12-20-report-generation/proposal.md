# Proposal

## Why

O fluxo do SaudIA chega agora ao passo 5: gerar o rascunho do laudo. As fases anteriores entregaram os modelos de laudo confirmados (estrutura com campos fixos e variáveis), os pacientes, o índice de PDFs do Drive associados a cada paciente, a chave de IA do profissional e a fila de tarefas. Falta a peça que junta tudo: baixar os arquivos do paciente, **pseudonimizar** o texto, pedir à IA só os campos variáveis e guardar o rascunho para o profissional revisar e aprovar. Sem a pseudonimização nada pode ir à IA, e sem a aprovação humana nenhum laudo pode ser emitido.

## What Changes

- Novo módulo `reports` (`models/ schemas/ routers/ services/ repositories/`) com a tabela `reports` (migração 0007), isolada por RLS e por filtro de dono. O conteúdo do laudo (cópia da estrutura do modelo, valores dos campos e trilha dos arquivos) fica **cifrado** (Fernet) numa coluna; as colunas em claro guardam só ids, estado, códigos e datas.
- Geração em segundo plano (tarefa `report.generate` na fila): baixa, só em memória, os PDFs que o profissional confirmou, extrai o **texto**, pseudonimiza, pede à IA do próprio profissional apenas os campos variáveis e valida a resposta. A IA nunca recebe PDF anexado, nome de arquivo nem identificador do paciente.
- Política de arquivos (decidida na exploração): só texto. PDF escaneado (sem texto), ilegível, grande demais ou acima do limite de texto fica **fora da geração**, com o motivo guardado no laudo e mostrado ao profissional. Limites: 10 arquivos por laudo, 10 MB e 20 páginas por PDF, 120 mil caracteres de texto no total.
- Confirmação dos arquivos: o profissional escolhe e confirma explicitamente os arquivos do paciente (os já indexados no Drive) antes de qualquer envio; sem confirmação não há geração.
- Novo componente `shared/pseudonymization`: troca nome, número de identificação e data de nascimento do paciente, além de CPF, e-mail e telefone encontrados no texto, por códigos (`[PACIENTE_1]`, `[CPF_1]`...), restaura os códigos nos valores devolvidos pela IA e **falha fechado** se ainda restar o nome do paciente depois da troca.
- Revisão: o profissional edita os valores dos campos variáveis, aprova o laudo (`approved`; editar depois volta a rascunho), tenta de novo uma geração que falhou e exclui o laudo. A aprovação é o único caminho para a exportação (fase seguinte).
- Extensões públicas pequenas em módulos existentes: `integrations` ganha a leitura sob demanda do PDF de um arquivo do índice (`alt=media`, só memória) e `templates` ganha a leitura da estrutura de um modelo **confirmado**.
- API sob `/api/v1/reports`, exclusiva do profissional (admin recebe 403). Nenhuma dependência nova (`pypdfium2` já extrai o texto; `httpx` já fala com o Google).

## Capabilities

### New Capabilities
- `pseudonymization`: troca de identificadores por códigos antes de qualquer envio à IA, restauração nos resultados e falha fechada quando um identificador sobra.
- `report-generation`: criar um laudo para um paciente a partir de um modelo confirmado, com confirmação dos arquivos, política de só texto, limites, preenchimento só dos campos variáveis pela IA, validação e falhas padronizadas.
- `report-review`: consultar, editar, aprovar, repetir e excluir o rascunho, com conteúdo cifrado, isolamento entre profissionais e sem conteúdo em log.

### Modified Capabilities
- `google-drive-connection`: novo requisito de leitura sob demanda do conteúdo de um arquivo do índice (só em memória, só do próprio profissional, com limite de tamanho). O requisito existente de que a **sincronização** não baixa conteúdo não muda.

## Impact

- **Módulos afetados:** `reports` (novo); `shared/pseudonymization` (novo); `integrations` (método público de leitura do PDF e do cliente do Google); `templates` (leitura pública da estrutura confirmada); `patients` (só leitura via service existente); `identity` (`AICredentialService.provider()` e `CurrentProfessional`, já públicos); `shared/jobs` (tarefa `report.generate`); `app/worker.py` (registro do executor); `app/config.py` (sem variável nova).
- **API:** `POST /api/v1/reports` (202), `GET /api/v1/reports` e `GET /api/v1/reports/{id}`, `PATCH /api/v1/reports/{id}`, `POST /api/v1/reports/{id}/approve`, `POST /api/v1/reports/{id}/retry` (202) e `DELETE /api/v1/reports/{id}`. Laudo de outro profissional responde 404 igual ao inexistente.
- **Banco:** migração 0007 com `reports` (`patient_id` com `ON DELETE CASCADE`, para a exclusão definitiva do paciente levar os laudos; `template_id` com `ON DELETE SET NULL`, porque o laudo guarda a cópia da estrutura), `ENABLE`+`FORCE` RLS e política por dono.
- **LGPD/privacidade:** este é o ponto em que dado de saúde chega à IA. Só texto pseudonimizado sai da aplicação, pela chave do próprio profissional, e nenhum arquivo, nome de arquivo ou identificador vai junto. O conteúdo baixado do Drive vive só na memória do worker e o laudo fica cifrado no banco. Nada de conteúdo, texto de PDF, valor de campo, prompt, nome de paciente ou de arquivo em log (só ids, estados e códigos). A pseudonimização só troca identificadores conhecidos: um nome de terceiro digitado em texto livre (mãe, escola) não é detectado, e isso fica registrado como risco residual para a revisão jurídica.
- **Revisão humana:** a IA gera só rascunho; nada é exportável sem a aprovação explícita do profissional.

## Fora do escopo

- Exportação em PDF e Word (mudança `report-export`, a seguir) e a tela do editor e da confirmação de arquivos (frontend, depende da `libPersonal`).
- OCR e envio de PDF escaneado ou de imagem à IA.
- Texto rico livre no editor: nesta fase a revisão é campo a campo; o layout vem sempre do modelo.
- Editar campos fixos do modelo no laudo, regenerar um rascunho que já existe (cria-se outro laudo) e histórico de versões.
- Detecção de nomes de terceiros no texto livre, auditoria de acessos do módulo `compliance`, logo do modelo e verificação do Google.
