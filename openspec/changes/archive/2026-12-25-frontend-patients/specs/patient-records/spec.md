# Spec Delta

## ADDED Requirements

### Requirement: Respostas de paciente sem cache
O sistema SHALL enviar `Cache-Control: no-store` em todas as respostas da API de pacientes, inclusive nas de erro, para que dado pessoal de paciente não fique guardado pelo navegador nem por intermediários.

#### Scenario: Listagem sem cache
- **GIVEN** um profissional autenticado
- **WHEN** ele lista os pacientes
- **THEN** a resposta traz `Cache-Control: no-store`

#### Scenario: Consulta e erro sem cache
- **WHEN** o profissional consulta um paciente, ou a requisição falha com 404 ou 409
- **THEN** a resposta também traz `Cache-Control: no-store`
