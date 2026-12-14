# Phoenix em modo overlay (uso pessoal num projeto de equipe)

Este projeto é da equipe, que **não** usa o processo Phoenix. O usuário mantém, só para ele, uma camada
Phoenix em `.phoenix/` — um repositório git privado e separado, invisível para o git da equipe.

| Onde | O quê | Quem vê |
|---|---|---|
| `.phoenix/spec/`, `.phoenix/evals/`, `.phoenix/decisions/` | fonte da verdade do usuário | só ele (repo privado) |
| `.phoenix/scripts/gates.d/` | como rodar os evals com a stack do projeto | só ele |
| o resto do projeto | código, testes, CI e convenções da equipe | todos |

## Sempre
1. **As convenções da equipe mandam** no código, nos testes da equipe, nos commits, nas branches e nos PRs.
   O Phoenix é uma camada sua por cima, não uma regra do projeto.
2. Nunca coloque arquivos Phoenix no git da equipe: nada de `git add .phoenix`, `CLAUDE.local.md`,
   `.claude/settings.local.json` ou `.claude/skills/<skill Phoenix>/`. Eles já estão em `.git/info/exclude`.
   Não altere `.gitignore`, CI ou configuração da equipe por causa do Phoenix.
3. Não mencione spec, IDs (B1…), evals ou ADRs do Phoenix em commits, PRs ou comentários da equipe.
4. Antes de mexer em um módulo, leia `.phoenix/spec/<modulo>.md` e as ADRs que ela cita.
5. Mudanças seguem `/mudanca`. Nunca altere `.phoenix/spec/`, `.phoenix/evals/` ou `.phoenix/decisions/`
   para fazer algo passar; se um eval parecer errado, **pare e pergunte**. Essas edições pedem aprovação.
6. Todo eval declara o que cobre: `covers: B1, I2` ou `covers("B1")`. Item que só uma pessoa consegue
   verificar leva `<!-- manual -->` e um roteiro em `.phoenix/evals/<modulo>/manual/<ID>.md`.
7. Evals testam comportamento observável pela interface pública do módulo; ficam em `.phoenix/evals/<modulo>/`
   e rodam com as ferramentas de teste do projeto, sem mudar a configuração da equipe.
8. A tarefa só termina com `bash .phoenix/scripts/gates.sh` verde (o hook Stop verifica).

## Commits (dois repositórios)
- **Implementação → repo da equipe**, com as convenções da equipe (mensagem, branch, PR).
- **Spec, evals e ADRs → `.phoenix/`** (`git -C .phoenix ...`), no formato de `.phoenix/.gitmessage`,
  citando o commit da equipe (`Projeto: <branch>@<sha curto>`) quando houver.
- Faça os dois só quando o usuário pedir; não faça push em nenhum deles sem pedido.

## Mudanças da equipe
Depois de atualizar o código da equipe (`git pull`), gates vermelhos significam que alguém mudou um
comportamento que o usuário especificou. Não "conserte" a spec nem o código: mostre ao usuário o que mudou
e pergunte se ele quer aceitar (atualizar a spec via `/mudanca`) ou levar o assunto à equipe.

## Skills
- `/iniciar` — configura os gates de `.phoenix/` para a stack do projeto (uma vez).
- `/extrair-spec <modulo>` — ponto de partida: gera spec + evals do código que já existe.
- `/mudanca <descrição>` — pipeline de alteração.
- `/regenerar <modulo>` — teste da deleção, numa branch local que nunca vai para a equipe.
