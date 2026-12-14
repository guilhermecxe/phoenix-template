---
name: mudanca
description: Pipeline para qualquer alteração no projeto (feature, mudança de regra, bug ou refatoração). Atualiza spec, evals e ADR antes do código e para para revisão humana. Use sempre que o usuário pedir para adicionar, mudar, corrigir ou refatorar algo.
argument-hint: "[descrição da mudança]"
---

# /mudanca

Pedido do usuário: $ARGUMENTS

Siga as fases **em ordem**. Não pule a revisão da Fase D.

## Onde estão os arquivos
- Se existir `.phoenix/overlay` na raiz do projeto: **modo overlay**. A raiz Phoenix `<P>` é `.phoenix/`
  (repositório privado do usuário) e valem também as regras de `.phoenix/CLAUDE.overlay.md`.
- Caso contrário: **modo completo**. `<P>` é a raiz do projeto.

Os caminhos `spec/`, `evals/`, `decisions/`, `scripts/` e `.phoenix-state/` abaixo são relativos a `<P>`.

## Fase A — Triagem
Leia `spec/` dos módulos envolvidos e as ADRs citadas. Classifique e diga ao usuário em uma linha:

- **comportamento** (nova regra ou mudança de regra) → fases B, C, D, E, F.
- **bug** → primeiro um eval que reproduz o bug (Fase C), depois avalie se falta um item na spec
  (bug costuma ser requisito implícito) → C, B se houver escolha, D, E, F.
- **refatoração / regeneração** (comportamento idêntico) → direto para E. Spec e evals não mudam;
  se precisar mudar qualquer um deles, não é refatoração — volte à triagem.

Se o pedido for ambíguo sobre comportamento, pergunte antes de seguir.

## Fase B — Decisão (só se houver escolha real)
Crie uma ADR quando existir mais de um caminho plausível ou a regra vier de um erro já ocorrido.
Copie `decisions/_template.md` para `decisions/NNNN-titulo-curto.md` (próximo número), `Status: proposta`.
Se substitui uma ADR existente, **não edite o conteúdo dela**: só a linha de Status (`substituída por [[NNNN]]`).

## Fase C — Spec e evals
1. Edite `spec/<modulo>.md` (crie a partir de `spec/_template.md` se for módulo novo):
   - IDs novos continuam a sequência (B1, B2…); **nunca reutilize** um ID.
   - Item removido vai para `## Removidos` como `- ~~B3~~ motivo [[NNNN]]`, e seus evals são apagados.
   - Escreva o QUÊ, não o COMO.
2. Escreva os evals em `evals/<modulo>/`, declarando `covers: ...` ou `covers(...)`, testando pela
   interface pública do módulo. Para invariantes, prefira testes de propriedade se a linguagem tiver
   ferramenta para isso. Comportamento de LLM → casos golden que verificam efeitos, não texto exato.
   Se um item só puder ser verificado por uma pessoa, primeiro tente reescrevê-lo até ficar testável.
   Se não der, marque-o com `<!-- manual -->` e escreva o roteiro em `evals/<modulo>/manual/<ID>.md`
   a partir de `evals/_roteiro-manual.md` (passos reprodutíveis e resultado esperado observável).
3. Rode `python3 scripts/check_spec_coverage.py` (precisa estar verde) e os evals novos:
   eles **devem falhar**, pelo motivo certo. Eval novo que já passa não testa a mudança — reescreva.
4. Escreva `aguardando-revisao` em `.phoenix-state/fase`.

## Fase D — Revisão do usuário (PARE AQUI)
Apresente de forma curta:
- classificação e resumo da intenção;
- diff da spec (IDs novos/alterados/removidos);
- lista dos evals novos e por que falham hoje;
- roteiros manuais novos ou alterados, se houver;
- ADR proposta, se houver.

Termine a resposta pedindo aprovação. Não implemente nada até o usuário aprovar.
Se ele pedir ajustes, volte à Fase C.

## Fase E — Implementação
Após a aprovação:
1. Apague `.phoenix-state/fase`. Mude a ADR para `Status: aceita`.
2. Implemente (e escreva unit tests à vontade), respeitando as ADRs e `spec/arquitetura.md` se existir.
   No overlay, a implementação e os testes de unidade seguem as convenções da equipe.
3. Rode `bash scripts/gates.sh` e repita até ficar verde.
   - **Proibido** editar `spec/` ou `evals/` nesta fase. Se um eval parecer errado, pare e pergunte.
4. Atualize `## Implementação` e `## Interface pública` da spec se mudaram (pede aprovação — é esperado).

## Fase F — Commit com proveniência
Modo completo: na `main` (fluxo trunk-based), dois commits, usando o formato de `.gitmessage`:
1. `spec(<modulo>): <resumo>` — spec + evals + ADR.
2. `impl(<modulo>): <resumo>` — implementação.

No corpo: IDs afetados, ADR, e 2–4 linhas resumindo a conversa que originou a mudança
(o que o usuário pediu, o que foi decidido na revisão). Para refatoração, apenas o commit `impl`.
Cada commit precisa passar no pre-commit (gates rápidos); nunca use `--no-verify`.
Não faça push sem o usuário pedir.

**Modo overlay:** são dois repositórios. Faça os commits só quando o usuário pedir:
1. implementação no repositório da equipe, **com as convenções da equipe** (sem citar spec, IDs ou evals);
2. spec + evals + ADR em `.phoenix/` (`git -C .phoenix commit`), no formato de `.phoenix/.gitmessage`,
   com a linha `Projeto: <branch>@<sha curto do commit da equipe>`.
