# Proposal

## Why

O passo 4 do fluxo do SaudIA é conectar a fonte de dados dos pacientes. Sem isso, a geração do laudo (fase `reports`) não sabe quais arquivos pertencem a quem. As Fases 2 e 3 entregaram pacientes, modelos de laudo, a fila de tarefas e a criptografia de segredos; falta o módulo `integrations`, que liga a pasta do Google Drive do profissional aos pacientes dele, sem deixar a IA decidir o dono de nenhum arquivo.

## What Changes

- Novo módulo `integrations` (`models/ schemas/ routers/ services/ repositories/`) com as tabelas `drive_connections` e `drive_files` (migração 0006), isoladas por RLS e por filtro de dono.
- Conexão com o Google Drive por OAuth 2.0 (fluxo de servidor web), com o escopo `drive.readonly` (somente leitura, decidido na exploração). O token de atualização fica criptografado, nunca vai ao navegador nem a log, e o profissional pode desconectar (revoga no Google e apaga tudo o que foi indexado).
- Escolha da pasta do Drive: listar pastas para o profissional escolher e gravar a pasta conectada. O sistema só consulta essa pasta.
- Sincronização em segundo plano (tarefa `drive.sync` na fila): lista só os **metadados** dos PDFs da pasta (id, nome, tipo, tamanho, data) e guarda o índice. O conteúdo dos arquivos **não** é baixado nem guardado nesta fase.
- Associação de arquivo a paciente por regra fixa, pela convenção `Nome do Paciente - 0123.pdf` (número opcional). Sem correspondência única, o arquivo vai para a lista de **não identificados**, com o motivo. A associação manual pelo profissional tem prioridade e sobrevive às próximas sincronizações.
- API para consultar o estado da conexão, listar arquivos (identificados e não identificados), associar e desfazer a associação manualmente.
- Pequena extensão pública no módulo `patients`: busca de pacientes ativos por nome (e número) para a associação automática.
- Novas variáveis de ambiente (opcionais): `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` e `FRONTEND_URL`. Sem elas, a integração responde 503 e o resto do sistema segue normal. Nenhuma dependência nova (usa `httpx`, já presente).

## Capabilities

### New Capabilities
- `google-drive-connection`: conectar, desconectar e acompanhar a conexão do profissional com o Google Drive (OAuth somente leitura, token criptografado, escolha da pasta, sincronização em segundo plano com códigos de erro padronizados) e o isolamento dessa conexão.
- `drive-file-association`: índice de metadados dos PDFs da pasta, associação automática ao paciente pela convenção de nome, lista de não identificados, associação manual e isolamento dos arquivos entre profissionais.

### Modified Capabilities
<!-- Nenhuma: nenhum requisito das specs existentes muda. A busca nova em `patients` é uma extensão interna sem mudar comportamento da API de pacientes. -->

## Impact

- **Módulos afetados:** `integrations` (novo); `patients` (um método público de busca por identidade, sem mudar API nem banco); `identity` (autorização e `require_roles`); `shared/jobs` (nova tarefa `drive.sync`); `shared/crypto` (reuso); `app/worker.py` (registro do executor); `app/config.py` (variáveis do Google). `templates`, `reports` e `organizations` não são tocados.
- **API:** novos endpoints sob `/api/v1/integrations/google-drive`, exclusivos do profissional; o admin recebe 403 e nunca vê conexão nem arquivo. O retorno do Google (`callback`) identifica o profissional pelo parâmetro `state` assinado, porque o navegador chega sem cabeçalho de autorização.
- **Banco:** migração 0006 com `drive_connections` e `drive_files`, `ENABLE`+`FORCE` RLS e política por dono.
- **LGPD/privacidade:** o nome do arquivo contém o nome do paciente, que é dado pessoal sensível no contexto de saúde. Ele fica só em `drive_files`, sob RLS, nunca em log. O sistema não baixa nem guarda o conteúdo dos arquivos nesta fase (só metadados). O escopo `drive.readonly` enxerga o Drive todo, por isso a aplicação só consulta a pasta escolhida, nunca outras. O token fica criptografado, sem aparecer em resposta ou log, e a desconexão revoga no Google e apaga o índice. A associação é determinística e nunca decidida pela IA. Nada vai à IA nesta fase, então a pseudonimização não se aplica ainda.
- **Operação:** `drive.readonly` é escopo restrito do Google. Na piloto o app pode ficar em modo de teste; para abrir a outras clínicas é preciso passar pela verificação do Google, que fica como pendência fora do código.

## Fora do escopo

- Baixar ou guardar o conteúdo dos arquivos, ler o texto dos PDFs e enviar qualquer dado à IA (fase `reports`, que baixa sob demanda, em memória).
- Tela de conexão, seletor de pasta e lista de não identificados (frontend, depende da `libPersonal`).
- Subpastas: só os arquivos diretos da pasta escolhida entram.
- Arquivos que não sejam PDF (Google Docs, imagens, Word) e nomes com acento diferente ou grafia aproximada: a correspondência é por nome igual, sem diferenciar maiúsculas.
- Sincronização automática periódica e notificações de mudança do Drive: a sincronização é pedida pelo profissional.
- Outras fontes de dados e vários Drives ou pastas por profissional.
- Verificação do app pelo Google e o contrato/termos de tratamento de dados (pendências jurídicas e operacionais da seção 10 do `AGENTS.md`).
