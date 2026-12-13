# role-based-access Specification

## Purpose

Definir os papéis admin e profissional e entregar aos demais módulos uma forma única e testada de exigir autenticação e papel, garantindo que o admin nunca alcance conteúdo clínico.

## Requirements

### Requirement: Papéis do sistema
O sistema SHALL reconhecer exatamente dois papéis, `admin` e `profissional`, atribuídos na criação da conta e MUST NOT permitir que o próprio usuário altere o seu papel.

#### Scenario: Papel presente na identidade
- **GIVEN** um usuário autenticado
- **WHEN** a identidade dele é consultada
- **THEN** ela traz exatamente um dos dois papéis

#### Scenario: Troca de papel recusada
- **GIVEN** um usuário autenticado
- **WHEN** ele tenta alterar o próprio papel por qualquer rota
- **THEN** a alteração é recusada

### Requirement: Rotas exigem autenticação por padrão
O sistema SHALL recusar com 401 qualquer rota de negócio chamada sem access token válido, e SHALL manter públicas apenas as rotas explicitamente abertas (saúde e o fluxo de login).

#### Scenario: Rota protegida sem token
- **GIVEN** uma rota protegida
- **WHEN** o cliente a chama sem credencial
- **THEN** a resposta é 401

#### Scenario: Rotas públicas
- **GIVEN** as rotas de saúde e de login
- **WHEN** o cliente as chama sem credencial
- **THEN** elas respondem normalmente

### Requirement: Autorização por papel
O sistema SHALL oferecer uma dependência de autorização que aceita um ou mais papéis e responde 403 quando o papel do usuário não é permitido.

#### Scenario: Papel permitido
- **GIVEN** uma rota restrita a admin
- **WHEN** um admin a chama
- **THEN** a requisição é aceita

#### Scenario: Papel não permitido
- **GIVEN** uma rota restrita a admin
- **WHEN** um profissional a chama
- **THEN** a resposta é 403

### Requirement: Admin sem acesso a conteúdo clínico
O sistema MUST NOT permitir que o papel admin acesse rotas de conteúdo clínico, e a autorização dessas rotas SHALL exigir o papel profissional e a posse do registro.

#### Scenario: Admin em rota clínica
- **GIVEN** uma rota marcada como clínica, restrita ao papel profissional
- **WHEN** um admin autenticado a chama
- **THEN** a resposta é 403

#### Scenario: Profissional em rota clínica
- **GIVEN** a mesma rota clínica
- **WHEN** um profissional autenticado a chama
- **THEN** a requisição é aceita pela camada de papéis
