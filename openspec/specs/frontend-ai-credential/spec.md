# frontend-ai-credential Specification

## Purpose

Permitir que o profissional cadastre, teste e remova a própria credencial de IA pelo navegador, sem que a chave seja exibida de volta nem guardada fora do envio.

## Requirements

### Requirement: Cadastro da credencial de IA
O sistema SHALL oferecer em `/configuracoes/ia` um formulário com provedor, modelo, chave de API e endereço base opcional, SHALL validar no navegador que provedor, modelo e chave foram informados antes de enviar, e SHALL mostrar o motivo quando a API recusar o envio.

#### Scenario: Salvar a credencial
- **GIVEN** o formulário preenchido com dados fictícios
- **WHEN** o profissional salva
- **THEN** a credencial é enviada, o formulário passa a mostrar a chave mascarada e o aviso diz apenas "Credencial salva"

#### Scenario: Campo obrigatório vazio
- **WHEN** o profissional tenta salvar sem informar provedor, modelo ou chave
- **THEN** o formulário mostra o erro no campo e nada é enviado

#### Scenario: Erro de validação do servidor
- **WHEN** a API responde 422 com um motivo
- **THEN** o motivo aparece no formulário e provedor, modelo, endereço e chave continuam preenchidos

### Requirement: Chave de API nunca exibida
O sistema MUST NOT exibir, guardar em estado depois do envio, colocar em URL, aviso, console, `localStorage` ou `sessionStorage` a chave de API, SHALL mostrar apenas a versão mascarada devolvida pela API, e SHALL limpar o campo da chave depois de salvar.

#### Scenario: Credencial já cadastrada
- **GIVEN** um profissional com credencial cadastrada
- **WHEN** ele abre `/configuracoes/ia`
- **THEN** a tela mostra provedor, modelo e a chave mascarada, e o campo da chave está vazio

#### Scenario: Chave fora do armazenamento
- **WHEN** o profissional digita e salva uma chave fictícia
- **THEN** `localStorage` e `sessionStorage` não contêm a chave e o campo é esvaziado

### Requirement: Teste da credencial
O sistema SHALL permitir testar a credencial cadastrada e SHALL mostrar o resultado como sucesso ou como o motivo padronizado da falha, em pt-BR, sem expor a chave nem texto livre do provedor.

#### Scenario: Teste com sucesso
- **GIVEN** uma credencial cadastrada
- **WHEN** o profissional escolhe testar e a API informa sucesso
- **THEN** a tela mostra que a credencial funciona

#### Scenario: Teste com falha
- **WHEN** a API informa falha com um código de erro
- **THEN** a tela mostra a mensagem fixa correspondente ao código

### Requirement: Remoção da credencial
O sistema SHALL permitir remover a credencial depois de uma confirmação, e SHALL voltar ao formulário vazio quando ela for removida.

#### Scenario: Remover com confirmação
- **GIVEN** uma credencial cadastrada
- **WHEN** o profissional escolhe remover e confirma
- **THEN** a credencial deixa de existir e o formulário volta vazio

#### Scenario: Cancelar a remoção
- **WHEN** o profissional abre a confirmação e cancela
- **THEN** nenhuma requisição de remoção é enviada

### Requirement: Acesso somente do profissional à credencial
O sistema SHALL mostrar o item "Credencial de IA" no menu e liberar `/configuracoes/ia` somente ao papel `profissional`, e SHALL exibir "acesso negado" ao admin que abrir a rota.

#### Scenario: Menu do profissional
- **GIVEN** um usuário com o papel `profissional`
- **WHEN** a área autenticada é exibida
- **THEN** o menu mostra "Credencial de IA"

#### Scenario: Admin sem acesso
- **GIVEN** um usuário com o papel `admin`
- **WHEN** ele abre `/configuracoes/ia`
- **THEN** o menu não mostra o item e a tela exibe "acesso negado"
