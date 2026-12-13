---
name: revisar-spec
description: Revisa se a última spec/mudança do SaudIA foi implementada de acordo com as regras do AGENTS.md (arquitetura modular, isolamento, privacidade, testes, convenções). Use ao terminar de aplicar uma mudança OpenSpec, antes do verify/archive, ou quando o Daniel pedir /revisar-spec.
---

# Revisar spec

Confere o código da última mudança contra o AGENTS.md. Só sugere: nada é alterado sem o Daniel aprovar.

## Passos

1. **Descubra o alvo.** Use a mudança ativa (`openspec list --json`) ou o intervalo de commits da última spec. Defina `BASE` como o commit anterior ao início da mudança (ex.: `git log` ou o commit `docs: add <change>`).
2. **Checagem mecânica** (sem custo de tokens). Rode a partir da raiz:
   `python .claude/skills/revisar-spec/scripts/check_rules.py --base BASE`
   Ela acusa: import de repository entre módulos, provedor de IA fora de `shared/ai`, query direta em service, log com f-string, teste fora de `test_deveria_*` ou sem `# Arrange`. `[aviso]` é suspeita para olhar, `ERRO` quebra uma regra.
3. **Revisor (agente).** Dispare um único agente (`Agent`, modelo `sonnet`, `subagent_type: general-purpose`) com o prompt abaixo. Passe o `git diff BASE -- backend` e peça só a lista de achados. Não passe o repositório inteiro.
4. **Relate** em pt-BR, curto: achados do script + achados do agente, cada um com arquivo:linha, regra do AGENTS.md e sugestão. Separe **violações** de **sugestões**. Se nada for achado, diga isso em uma linha. Pergunte quais corrigir.

## Prompt do agente revisor

> Você é revisor de código do SaudIA. Leia `AGENTS.md` (seções 3, 4, 6, 7, 11) e o diff recebido. Não rode testes nem edite arquivos. Aponte apenas o que o script mecânico NÃO pega:
> - Service com acesso direto a dados, regra de negócio em router, ou módulo usando internals de outro (só services públicos).
> - Isolamento: acesso a dado clínico sem filtro por dono e sem RLS; admin alcançando dado clínico; 404 distinguindo "de outro dono" de "inexistente".
> - Privacidade: conteúdo de laudo, dado de paciente, prompt, chave ou token em log, resposta ou mensagem de erro; dado identificável indo à IA sem pseudonimizar; dado real em teste/fixture.
> - Tarefa pesada rodando na requisição em vez da fila.
> - Testes: falta de teste de regressão/isolamento/log onde a regra exige; nomes pouco explícitos; AAA ausente; dependência real onde deveria haver mock (unitário).
> - Convenções: funções grandes, comentários que não dizem o que fazem/retornam, falta de regions/ordem alfabética quando faria sentido, código com cara de iniciante, camada criada "por precaução".
> Responda em pt-BR com uma lista: `arquivo:linha — regra (AGENTS §n) — problema — sugestão`. No máximo 15 itens, os mais importantes primeiro. Se não houver nada, responda "Sem achados".

## Observações

- O hook `.claude/hooks/spec_concluida.py` (configurado em `.claude/settings.json`) roda a checagem mecânica sozinho quando a última tarefa do `tasks.md` é marcada e lembra de chamar esta skill. O agente revisor continua sendo um passo deliberado.
- O custo fica baixo porque o agente só vê o diff da mudança e devolve uma lista curta.
- Rode antes de `openspec-verify-change`: o verify checa a spec, esta skill checa os padrões.
