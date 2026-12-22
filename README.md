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
scripts/       gates.sh, gates.d/ (gates da stack), verificadores (scripts/README.md)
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

Requisitos na máquina: `git`, `bash` e `python3` (usados pelos gates e hooks, só biblioteca padrão).
Confira com `python3 -c ""`: precisa terminar sem erro. No Windows, o `python3` pode ser só o atalho da
Microsoft Store, que existe no PATH mas não executa Python. O `gates.sh` cai para `python` nesse caso,
mas os hooks do Claude Code chamam `python3` diretamente; se o teste falhar, instale o Python e desative
os "Aliases de execução de aplicativo" do `python3.exe` nas configurações do Windows.
No Windows, o `bash` é o do **Git for Windows**: o hook Stop o localiza a partir do `git.exe` (nunca usa o
`bash.exe` do WSL, em `System32`). Para usar outro, defina `PHOENIX_BASH` com o caminho completo. O
`.gitattributes` mantém os `.sh` com final de linha LF mesmo com `core.autocrlf=true`; num clone antigo,
rode `git add --renormalize . && git commit` uma vez.

## Fluxo de trabalho

Trunk-based: commits pequenos direto na `main`. Cada commit passa pelo pre-commit e cada push pelo CI,
com os mesmos gates. A única branch do processo é a do `/regenerar`, que é descartável.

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
| Hook `Stop` | Não deixa o Claude encerrar com gates vermelhos (até 3 tentativas; depois libera e avisa). Só vale para sessões que **alteraram arquivos**: uma sessão que só conversou ou leu termina normalmente, mesmo com mudanças pendentes de outra sessão |
| Hooks `PostToolUse` / `PreToolUse` (Bash) | `track_changes.py` marca a sessão quando ela edita um arquivo do projeto ou roda um comando que muda o repositório |
| `scripts/gates.sh` | spec-coverage + eval apagado só com `~~ID~~` na spec + testes dos verificadores + cada `scripts/gates.d/*.sh` da stack |
| `.githooks/pre-commit` | Mesmos gates (modo rápido) antes de cada commit |
| CI | Mesmos gates, cobrindo todos os commits de cada push na `main` |

## Convenções

- **Spec**: itens `- B1: ...`. Nunca reutilize ID. Item removido vai para `## Removidos` como `- ~~B3~~ motivo`.
  Item que só uma pessoa consegue verificar: `<!-- manual -->` na linha e um roteiro em
  `evals/<modulo>/manual/<ID>.md`, com passos e resultado esperado (modelo: `evals/_roteiro-manual.md`).
  Os gates exigem o roteiro; executá-lo é com você.
- **Evals**: `evals/<modulo>/`, qualquer linguagem. Declare o que cobre com um comentário/chave
  `covers: B1, I2` (ou `cobre: [B1]` em YAML) ou uma anotação/helper `covers("B1")`.
  Outro módulo: `pagamento:B1`. Evals lentos/caros (ex.: LLM) devem ser pulados quando `PHOENIX_FAST=1`.
- **Gates da stack**: `scripts/gates.d/*.sh`, em ordem alfabética. O mínimo é um que execute os evals.
  Veja `scripts/gates.d/README.md`.
- **ADR**: só quando havia alternativa plausível ou a regra veio de um erro real. Imutável depois de aceita.
- **Commits**: separe `spec(...)` de `impl(...)`, com IDs, ADR e resumo da conversa (`git config commit.template .gitmessage`).

## Limitações conhecidas

- O hook de Bash é heurístico; comandos muito indiretos podem passar sem pedir aprovação.
  A barreira final é o CI.
- O comportamento de `"ask"` dos hooks em modo `bypassPermissions` não está documentado; nesse modo,
  conte com o pre-commit e o CI.
- O arquivo `.phoenix-state/fase` (que pausa o hook Stop durante a revisão) pode ser escrito pela própria IA.
  É uma conveniência, não uma trava.
