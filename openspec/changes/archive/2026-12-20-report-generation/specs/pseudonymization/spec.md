# pseudonymization Specification

## Purpose

Garantir que nenhum identificador do paciente chegue a um provedor de IA: o texto é trocado por códigos antes do envio, os códigos são restaurados no resultado e, se algum identificador sobrar, o envio é abortado.

## ADDED Requirements

### Requirement: Troca dos identificadores do paciente
O sistema SHALL, antes de enviar qualquer texto a um provedor de IA, trocar o nome completo do paciente, o número de identificação e a data de nascimento (nos formatos usuais) por códigos (`[PACIENTE_1]`, `[IDENTIFICADOR_1]`, `[NASCIMENTO_1]`), comparando sem diferenciar maiúsculas, acentos e espaços repetidos.

#### Scenario: Nome e data de nascimento do paciente
- **GIVEN** o paciente "Maria Exemplo", nascida em 05/03/2015, e um texto que cita "MARIA  EXEMPLO" e "05/03/2015"
- **WHEN** o texto é pseudonimizado
- **THEN** o resultado cita `[PACIENTE_1]` e `[NASCIMENTO_1]` e não contém o nome nem a data

### Requirement: Troca de identificadores genéricos
O sistema SHALL trocar por códigos próprios os CPFs, e-mails e telefones que apareçam no texto, mesmo que não sejam do paciente, e SHALL dar sempre o mesmo código ao mesmo valor dentro de um laudo.

#### Scenario: Identificadores genéricos
- **GIVEN** um texto com um CPF, um e-mail e um telefone de terceiros
- **WHEN** o texto é pseudonimizado
- **THEN** cada um vira um código próprio (`[CPF_1]`, `[EMAIL_1]`, `[TELEFONE_1]`) e o valor original não aparece no resultado

#### Scenario: Mesmo valor, mesmo código
- **GIVEN** um texto que cita o mesmo CPF duas vezes
- **WHEN** o texto é pseudonimizado
- **THEN** as duas ocorrências recebem o mesmo código

### Requirement: Restauração dos códigos
O sistema SHALL restaurar, nos valores devolvidos pela IA, apenas os códigos que ele mesmo criou naquele laudo, trocando-os de volta pelo valor original, e SHALL manter o mapa entre códigos e valores somente na memória da tarefa (nunca em banco, log ou resposta).

#### Scenario: Valor com código
- **GIVEN** uma resposta da IA com "A criança [PACIENTE_1] demonstra..."
- **WHEN** a resposta é restaurada
- **THEN** o texto traz o nome do paciente no lugar do código

#### Scenario: Código desconhecido
- **GIVEN** uma resposta da IA com um código que o sistema não criou, como `[PACIENTE_9]`
- **WHEN** a resposta é restaurada
- **THEN** o código é mantido como está, sem inventar um valor

### Requirement: Falha fechada
O sistema SHALL abortar o envio à IA quando, depois da troca, o nome do paciente (inteiro ou em parte, ignorando partículas e palavras de menos de 3 letras), o número de identificação ou a data de nascimento ainda aparecer no texto, e SHALL NOT enviar parte do texto nesse caso.

#### Scenario: Parte do nome ou nascimento que sobra
- **GIVEN** um texto em que só o sobrenome do paciente, ou a data de nascimento num formato por extenso, escapa da troca
- **WHEN** a verificação final detecta o valor no resultado
- **THEN** o envio é abortado e nada é enviado ao provedor

#### Scenario: Identificador que sobra
- **GIVEN** um texto em que o nome do paciente aparece quebrado por uma formatação que a troca não reconhece
- **WHEN** a verificação final detecta o nome no resultado
- **THEN** o envio é abortado com um erro de pseudonimização e nada é enviado ao provedor

### Requirement: Sem identificador em log
O sistema SHALL NOT gravar em log o texto original, o texto pseudonimizado, o mapa de códigos nem qualquer identificador do paciente.

#### Scenario: Pseudonimização com e sem falha
- **GIVEN** um nome e um CPF fictícios reconhecíveis no texto
- **WHEN** a pseudonimização conclui e quando ela falha
- **THEN** nenhum registro de log contém esses valores
