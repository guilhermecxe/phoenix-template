# scripts/

Verificações automáticas do processo Phoenix. São elas que garantem que spec, evals e decisões continuam
consistentes, sem depender de a IA lembrar das regras. Tudo aqui usa só `bash` e Python com a biblioteca
padrão, então funciona com qualquer linguagem de projeto.

Esta pasta é protegida: qualquer edição pede aprovação, porque mudar estas regras é mudar o processo.

## `gates.sh` — o ponto de entrada

```bash
bash scripts/gates.sh          # completo
bash scripts/gates.sh --fast   # rápido: os gates do projeto podem pular etapas lentas (PHOENIX_FAST=1)
```

Quem chama:
- o **pre-commit** (`.githooks/pre-commit`), antes de cada commit, com `--fast`;
- o **hook Stop** do Claude Code, que não deixa uma tarefa terminar com algo vermelho;
- o **CI** (`.github/workflows/gates.yml`), a cada push.

Etapas, nesta ordem:

| Etapa | O que confere |
|---|---|
| `spec-coverage` | Todo item da spec tem eval (ou roteiro manual); nenhum eval aponta para ID inexistente |
| `removed-evals` | Eval só pode ser apagado se a spec marcar o item como removido (`~~ID~~`) |
| `phoenix-tools` | Os testes dos próprios scripts desta pasta e dos hooks (`tests/`). Só roda quando `scripts/` ou `.claude/hooks/` têm alterações não commitadas, no CI ou com `PHOENIX_TOOLS=1`; fora disso aparece como "pulado" |
| `gates.d/*.sh` | As verificações da stack do projeto (rodar os evals, lint etc.) |

Termina com `GATES OK (<modo>)` ou com a lista das etapas que falharam.

## Verificadores

### `check_spec_coverage.py`
Cruza os IDs da spec (`B1`, `I1`, `Q1`…) com as marcações `covers` dos evals e confere:
- todo item ativo tem pelo menos um eval, e todo eval cita um ID que existe;
- IDs não se repetem nem reaproveitam um ID removido;
- toda ADR citada na spec (`[[0007]]`) existe em `decisions/`;
- todo item `<!-- manual -->` tem roteiro em `evals/<modulo>/manual/<ID>.md`, com `## Passos` e
  `## Resultado esperado`, e todo roteiro corresponde a um item manual.

### `check_removed_evals.py`
Compara com o commit anterior (ou, no CI, com o estado antes do push) e barra eval apagado sem o item
correspondente riscado na spec. É o que impede apagar o teste para fazer o código passar.

## `gates.d/` — a parte que muda por projeto

O template não conhece a linguagem do projeto. Rodar os evals fica a cargo de scripts que você
(ou o `/iniciar`) coloca aqui, como `30-evals.sh` com `pytest` ou `node --test`. Rodam em ordem
alfabética, com o diretório atual na raiz do projeto. Veja `gates.d/README.md` para exemplos por linguagem
e as variáveis disponíveis (`PHOENIX_EVALS`, `PHOENIX_FAST`…).

O mínimo obrigatório é um gate que execute os evals: se existir spec e `gates.d/` estiver vazio,
`gates.sh` falha.

## `acoplar.py` — só para o modo overlay

Instala o repositório Phoenix privado (`.phoenix/`) como camada pessoal de um projeto de equipe:
exclusões locais do git, `CLAUDE.local.md`, hooks em `.claude/settings.local.json`, cópias das skills e,
quando possível, um pre-commit local. Nada disso aparece no git da equipe.

```bash
git clone <seu-repo-phoenix> .phoenix && python3 .phoenix/scripts/acoplar.py
python3 .phoenix/scripts/acoplar.py --remover   # desfaz exatamente o que instalou
```

Rodar de novo atualiza a instalação (por exemplo, depois de `git -C .phoenix pull`).

## `tests/`

Testes de `check_spec_coverage.py`, `check_removed_evals.py`, `acoplar.py` e dos hooks do Claude Code
(`.claude/hooks/`), rodados pela etapa `phoenix-tools`. Se uma mudança num verificador ou hook quebrar a
lógica dele, os próprios gates acusam.

Os testes trabalham numa cópia mínima do processo (`tests/_skeleton.py`): só scripts, hooks, skills e
modelos, nunca o código, os evals ou os artefatos do projeto (`target/`, `node_modules/`…).

```bash
python3 -m unittest discover -s scripts/tests
```
