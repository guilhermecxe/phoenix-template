# phoenix-template

Template para projetos **regeneráveis**, em qualquer linguagem e arquitetura, inspirado em
[The Phoenix Architecture](https://chadfowler.com/regenerative-software/) (Chad Fowler).

A ideia: **spec + evals + decisões são o ativo**; a implementação é descartável e pode ser regenerada
a qualquer momento. Quem garante que nada se perde não é a memória da IA, e sim os gates.

## Estrutura

```
spec/          O QUÊ  — o que cada módulo promete, com IDs (B1 comportamento, I1 invariante, Q1 qualidade)
evals/         PROVA  — evals/<modulo>/, em qualquer linguagem, cada um declarando "covers: B1"
decisions/     PORQUÊ — ADRs imutáveis (inclusive a escolha de stack e de arquitetura)
scripts/       gates.sh, gates.d/ (gates da stack) e check_spec_coverage.py
.claude/       skills (/iniciar, /mudanca, /extrair-spec, /regenerar) e hooks
.githooks/     pre-commit que roda os gates
```

O template não impõe linguagem, pastas de código nem arquitetura. Isso é decidido no `/iniciar`
e registrado em ADRs.

## Começar um projeto

1. No GitHub: **Use this template** → novo repositório.
2. Clone e abra no Claude Code. Rode `/iniciar` (ou `/iniciar API em Go para ...`).
   Ele pergunta a stack, registra a decisão, cria os gates em `scripts/gates.d/`, ajusta o CI
   e ativa o pre-commit (`git config core.hooksPath .githooks`).
3. Em `.github/CODEOWNERS`, troque `@OWNER` pelo seu usuário e proteja a `main` com
   **Require review from Code Owners** e o check `gates`.

Requisitos na máquina: `git`, `bash` e `python3` (usados pelos gates e hooks, só biblioteca padrão).

## Uso no dia a dia (Claude Code)

| Situação | Comando |
|---|---|
| Configurar um projeto novo | `/iniciar` |
| Qualquer alteração (feature, regra, bug, refatoração) | `/mudanca <o que você quer>` |
| Trazer código existente para o processo | `/extrair-spec <modulo>` |
| Testar se um módulo é realmente regenerável | `/regenerar <modulo>` |

O `/mudanca` para depois de escrever spec + evals (vermelhos) e pede sua revisão.
Só depois da aprovação ele implementa.

## O que garante o processo

| Camada | O que faz |
|---|---|
| `CLAUDE.md` | Regras carregadas em toda sessão |
| Hook `PreToolUse` | Pede sua aprovação antes de qualquer edição em `spec/`, `evals/`, `decisions/`, `scripts/`, `.claude/`, `.github/`, `.githooks/`, `CLAUDE.md` |
| Hook `Stop` | Não deixa o Claude encerrar com gates vermelhos (até 3 tentativas; depois libera e avisa) |
| `scripts/gates.sh` | spec-coverage + testes do verificador + cada `scripts/gates.d/*.sh` da stack |
| `.githooks/pre-commit` | Mesmos gates (modo rápido) antes de cada commit |
| CI | Mesmos gates + resumo de alterações na fonte da verdade + bloqueia eval apagado sem `~~ID~~` na spec |
| CODEOWNERS | Revisão obrigatória sua em PRs que tocam a fonte da verdade |

## Convenções

- **Spec**: itens `- B1: ...`. Nunca reutilize ID. Item removido vai para `## Removidos` como `- ~~B3~~ motivo`.
  Item que não dá para automatizar: `<!-- sem-eval: motivo -->` na linha (vira aviso).
- **Evals**: `evals/<modulo>/`, qualquer linguagem. Declare o que cobre com um comentário/chave
  `covers: B1, I2` (ou `cobre: [B1]` em YAML) ou uma anotação/helper `covers("B1")`.
  Outro módulo: `pagamento:B1`. Evals lentos/caros (ex.: LLM) devem ser pulados quando `PHOENIX_FAST=1`.
- **Gates da stack**: `scripts/gates.d/*.sh`, em ordem alfabética. O mínimo é um que execute os evals.
  Veja `scripts/gates.d/README.md`.
- **ADR**: só quando havia alternativa plausível ou a regra veio de um erro real. Imutável depois de aceita.
- **Commits**: separe `spec(...)` de `impl(...)`, com IDs, ADR e resumo da conversa (`git config commit.template .gitmessage`).

## Limitações conhecidas

- O hook de Bash é heurístico; comandos muito indiretos podem passar sem pedir aprovação.
  A barreira final é CI + CODEOWNERS.
- O comportamento de `"ask"` dos hooks em modo `bypassPermissions` não está documentado; nesse modo,
  conte apenas com CI + CODEOWNERS.
- O arquivo `.phoenix/fase` (que pausa o hook Stop durante a revisão) pode ser escrito pela própria IA.
  É uma conveniência, não uma trava.
