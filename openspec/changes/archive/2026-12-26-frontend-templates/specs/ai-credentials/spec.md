# Spec Delta

## ADDED Requirements

### Requirement: Respostas da credencial sem cache
O sistema SHALL enviar `Cache-Control: no-store` em todas as respostas da API da credencial de IA, inclusive nas de erro, para que nem a chave mascarada nem os dados da credencial fiquem guardados pelo navegador nem por intermediários.

#### Scenario: Consulta sem cache
- **GIVEN** um profissional autenticado com credencial cadastrada
- **WHEN** ele consulta a credencial
- **THEN** a resposta traz `Cache-Control: no-store`

#### Scenario: Erro sem cache
- **WHEN** a requisição falha com 401, 404 ou 422
- **THEN** a resposta também traz `Cache-Control: no-store`
