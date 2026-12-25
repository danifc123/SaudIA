# Spec Delta

## MODIFIED Requirements

### Requirement: Aprovação explícita
O sistema SHALL permitir aprovar somente um laudo em rascunho, registrando a data da aprovação, e SHALL tratar o estado "aprovado" como a única condição para a exportação do laudo em PDF ou Word. A IA SHALL NOT aprovar nem alterar o estado de um laudo.

#### Scenario: Aprovar
- **GIVEN** um laudo em rascunho
- **WHEN** o profissional o aprova
- **THEN** o laudo fica "aprovado" com a data da aprovação

#### Scenario: Aprovar o que não é rascunho
- **WHEN** o profissional tenta aprovar um laudo "gerando" ou "falho"
- **THEN** a resposta é 409 e nada muda
