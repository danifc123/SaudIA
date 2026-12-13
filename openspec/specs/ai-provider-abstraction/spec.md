# ai-provider-abstraction Specification

## Purpose

Definir um contrato único para chamar provedores de IA, de modo que o sistema aceite Claude, OpenAI, Gemini e qualquer endpoint compatível com OpenAI sem que nenhum módulo conheça o provedor concreto.

## Requirements

### Requirement: Contrato único de provedor de IA
O sistema SHALL expor uma única interface de geração, usada por todos os módulos, que recebe instruções, mensagens e anexos opcionais (PDF ou imagem), e devolve texto ou JSON, independentemente do provedor configurado. Nenhum módulo SHALL chamar um provedor de IA fora dessa interface.

#### Scenario: Mesma chamada em provedores diferentes
- **GIVEN** duas credenciais configuradas, uma para Claude e outra para OpenAI
- **WHEN** um módulo pede a mesma geração por meio da interface
- **THEN** o módulo recebe o resultado no mesmo formato, sem precisar saber qual provedor respondeu

#### Scenario: Anexo visual enviado ao provedor
- **GIVEN** um provedor que aceita entrada visual
- **WHEN** a geração inclui um PDF ou imagem como anexo
- **THEN** o anexo chega ao provedor no formato que ele exige

### Requirement: Provedores suportados
O sistema SHALL suportar os provedores Claude (Anthropic), OpenAI, Google Gemini e um provedor compatível com OpenAI com endereço base informado pelo profissional, que cobre serviços como Ollama, OpenRouter e Groq. O sistema SHALL recusar um nome de provedor desconhecido.

#### Scenario: Provedor compatível com endereço próprio
- **GIVEN** uma credencial do tipo compatível com OpenAI com um endereço base
- **WHEN** uma geração é pedida
- **THEN** a requisição é enviada a esse endereço base e não ao da OpenAI

#### Scenario: Provedor desconhecido
- **WHEN** é solicitado um provedor que não existe na lista suportada
- **THEN** o sistema recusa com erro de provedor não suportado, sem fazer nenhuma chamada externa

### Requirement: Erros padronizados do provedor
O sistema SHALL traduzir as falhas de qualquer provedor em um conjunto fixo de erros (chave inválida, limite de uso, indisponibilidade, resposta inválida, tempo esgotado), cuja mensagem SHALL NOT conter a chave, o prompt nem o conteúdo da resposta.

#### Scenario: Chave recusada pelo provedor
- **WHEN** o provedor responde que a chave é inválida
- **THEN** o sistema levanta o erro de chave inválida, sem incluir a chave na mensagem

#### Scenario: Limite de uso ou indisponibilidade
- **WHEN** o provedor responde com limite de uso excedido ou erro de servidor
- **THEN** o sistema levanta o erro correspondente e o marca como passível de nova tentativa

#### Scenario: Tempo esgotado
- **WHEN** o provedor não responde dentro do tempo limite
- **THEN** o sistema levanta o erro de tempo esgotado em vez de ficar aguardando indefinidamente

### Requirement: Sem conteúdo ou chave em log
O sistema SHALL registrar nas chamadas de IA apenas o provedor, o modelo, o resultado e a duração, e SHALL NOT gravar em log, em nenhum nível, chaves de API, prompts, anexos ou respostas.

#### Scenario: Chamada bem-sucedida e com falha
- **GIVEN** uma chamada de IA com um prompt e uma chave reconhecíveis
- **WHEN** a chamada termina com sucesso e, em outro caso, com falha
- **THEN** nenhum log contém a chave, o prompt ou a resposta

### Requirement: Provedor falso para testes
O sistema SHALL oferecer um provedor falso e determinístico que não faz chamadas de rede, para que os testes e o desenvolvimento nunca dependam de chave real nem de dado real de paciente.

#### Scenario: Teste sem rede
- **GIVEN** a credencial do provedor falso
- **WHEN** uma geração é pedida
- **THEN** o resultado é produzido localmente, sem nenhuma requisição externa
