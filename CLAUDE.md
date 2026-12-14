# Regras do projeto (Phoenix / software regenerável)

> **Modo overlay:** se existir um arquivo `overlay` ao lado deste `CLAUDE.md`, este repositório é uma
> camada pessoal dentro de um projeto de equipe. Nesse caso valem as regras de `CLAUDE.overlay.md`,
> não as deste arquivo.

Este projeto separa o que **sobrevive** do que é **descartável**:

| Durável (fonte da verdade) | Descartável (regenerável) |
|---|---|
| `spec/` — o que o sistema promete, com IDs (B1, I1, Q1) | a implementação (onde a stack do projeto definir) |
| `evals/` — provas executáveis da spec, organizadas por módulo | unit tests da implementação |
| `decisions/` — ADRs: por que cada escolha foi feita | |

Linguagem, stack e arquitetura são decisões de cada projeto: ficam em `decisions/` (ADRs) e, se houver
regras de arquitetura que devam ser garantidas, em `spec/arquitetura.md` com evals próprios.

## Sempre
1. Antes de mexer em um módulo, leia `spec/<modulo>.md` e as ADRs que ela cita.
2. Qualquer mudança segue `/mudanca`. Refatoração pura também, pela trilha curta.
3. Nunca altere `spec/`, `evals/` ou `decisions/` para fazer algo passar. Se um eval parecer errado,
   **pare e pergunte**. Esses arquivos (e as regras em `.claude/`, `scripts/`, `.github/`, `.githooks/`)
   pedem aprovação do usuário a cada edição.
4. Todo eval declara o que cobre: `covers: B1, I2` (comentário/chave) ou `covers("B1")` (anotação/helper).
   Item que só uma pessoa consegue verificar leva `<!-- manual -->` e um roteiro em `evals/<modulo>/manual/<ID>.md`.
5. Evals testam o comportamento observável na fronteira do módulo, nunca detalhes internos.
6. A tarefa só termina com `bash scripts/gates.sh` verde (o hook Stop verifica).
7. Se você protege algo num unit test que não aceitaria perder, isso é requisito escondido:
   proponha um item na spec e mova o teste para `evals/`.

## Projeto novo
Se `scripts/gates.d/` não tiver nenhum `*.sh`, o projeto ainda não foi configurado: rode `/iniciar`.

## Fluxo de trabalho
Trunk-based: commits direto na `main`, pequenos e sempre com gates verdes (pre-commit e CI garantem).
A única exceção é o `/regenerar`, que trabalha numa branch descartável.

## Commits
Separe: um commit `spec:` (spec + evals + ADR) e um commit `impl:` (implementação). Use o modelo em
`.gitmessage` (IDs afetados, ADR, resumo da conversa que originou a mudança).

## Skills
- `/iniciar` — configura o projeto para a stack escolhida (gates, CI, convenções de evals).
- `/mudanca <descrição>` — pipeline completo de alteração.
- `/extrair-spec <modulo>` — gera spec + evals a partir de código existente.
- `/regenerar <modulo>` — teste da deleção: reescreve o módulo só a partir de spec + evals.
