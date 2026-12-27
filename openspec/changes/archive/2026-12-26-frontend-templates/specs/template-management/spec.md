# Spec Delta

## ADDED Requirements

### Requirement: Respostas de modelo sem cache
O sistema SHALL enviar `Cache-Control: no-store` em todas as respostas da API de modelos, inclusive nas de erro, para que a estrutura do modelo e o estado da importação não fiquem guardados pelo navegador nem por intermediários.

#### Scenario: Listagem e consulta sem cache
- **GIVEN** um profissional autenticado
- **WHEN** ele lista ou consulta um modelo
- **THEN** a resposta traz `Cache-Control: no-store`

#### Scenario: Erro sem cache
- **WHEN** a requisição falha com 401, 404, 409 ou 422
- **THEN** a resposta também traz `Cache-Control: no-store`

#### Scenario: Rota apenas parecida
- **WHEN** uma rota fora do prefixo de modelos, como `/health`, é consultada
- **THEN** o cabeçalho não é alterado
