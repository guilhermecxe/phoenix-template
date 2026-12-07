---
name: iniciar
description: Configura o Phoenix num projeto — num projeto novo criado do template (stack, gates, CI) ou num overlay pessoal dentro de um projeto de equipe (gates que rodam os evals com a stack existente). Use quando scripts/gates.d/ estiver vazio ou o usuário pedir para iniciar/configurar.
argument-hint: "[descrição do projeto e stack, opcional]"
disable-model-invocation: true
---

# /iniciar

Contexto dado pelo usuário: $ARGUMENTS

Primeiro descubra o modo:
- existe `.phoenix/overlay` na raiz do projeto → **modo overlay**: siga a seção "Modo overlay" no fim;
- caso contrário → **modo completo**: siga as seções 1 a 5.

## 1. Entender o projeto
Pergunte só o que não estiver no contexto acima (uma mensagem, perguntas curtas):
- O que o sistema faz, em 1–2 frases.
- Linguagem(ns) e stack. Se o usuário não souber, sugira 1–2 opções com o motivo.
- Ferramenta de testes preferida (sugira a padrão da linguagem).
- Se quer **regras de arquitetura garantidas automaticamente**. O padrão é **não**: só adicione se o
  usuário pedir explicitamente uma arquitetura.

## 2. Registrar as decisões
Crie ADRs a partir de `decisions/_template.md`, com Status `aceita`:
- `0001-linguagem-e-stack.md` — linguagem, gerenciador de pacotes, framework de testes, e por quê.
- `0002-arquitetura.md` — **só se** o usuário escolheu uma arquitetura. Nesse caso, crie também
  `spec/arquitetura.md` com IDs `A1…` e a configuração da ferramenta de verificação em
  `evals/arquitetura/` com comentário `covers: A1, A2, …` (veja `scripts/gates.d/README.md`).

## 3. Configurar o projeto
- Arquivos da stack (manifesto de dependências, configuração do framework de testes, `.gitignore`).
- Os evals ficam em `evals/<modulo>/`. Configure o runner da linguagem para enxergá-los e, se a
  linguagem permitir, crie um helper/anotação `covers(...)` que não faça nada em runtime
  (ex.: marcador do pytest registrado). Caso contrário, use o comentário `covers: B1`.
- Gates em `scripts/gates.d/` (veja exemplos em `scripts/gates.d/README.md`):
  - obrigatório: `30-evals.sh`, que executa os evals; respeite `PHOENIX_FAST=1` pulando evals lentos/caros;
  - recomendado: `10-lint.sh` e `20-unit.sh` (unit tests da implementação);
  - opcional: `40-arquitetura.sh`, só se houver `spec/arquitetura.md`.
- CI: em `.github/workflows/gates.yml`, substitua o passo "Ambiente do projeto" pela instalação da stack.
- Ative os hooks de git: `git config core.hooksPath .githooks`.

## 4. Provar que funciona
Crie um módulo mínimo de exemplo **só se o usuário quiser**; caso contrário, verifique assim:
- `bash scripts/gates.sh` termina com `GATES OK`;
- um eval temporário que falha deixa os gates vermelhos (apague-o depois).

## 5. Fechar
- Apresente o que foi configurado, em poucas linhas.
- Commit: `chore: inicia projeto (<stack>)`, com as ADRs no corpo.
- Sugira o próximo passo: `/mudanca <primeira funcionalidade>`.

---

## Modo overlay

O projeto é da equipe: a stack **já está decidida** e nada da equipe pode mudar. Tudo que você criar
fica em `.phoenix/` (repositório privado do usuário). Leia `.phoenix/CLAUDE.overlay.md` antes de começar.

### O1. Descobrir a stack (sem perguntar o que dá para ler)
Leia o manifesto de dependências, a configuração de testes, o CI e o README da equipe. Pergunte ao
usuário só o que não der para descobrir e quais módulos ele quer cobrir primeiro.

### O2. Registrar o contexto
`.phoenix/decisions/0001-stack-do-projeto.md` (Status `aceita`): descreve a stack **observada** e como
os evals vão rodar. Não é uma escolha do usuário — deixe isso claro no Contexto.

### O3. Configurar os gates em `.phoenix/scripts/gates.d/`
Os gates rodam com o diretório atual na **raiz do projeto da equipe**, com estas variáveis:
`PHOENIX_EVALS` (caminho absoluto de `.phoenix/evals`), `PHOENIX_ROOT`, `PHOENIX_PROJECT`, `PHOENIX_FAST`.
- obrigatório: `30-evals.sh`, que roda **só** `$PHOENIX_EVALS` com o executor de testes da equipe, usando
  opções de linha de comando — **sem** editar a configuração de testes da equipe. Se o executor precisar
  de configuração própria (ex.: `conftest.py` registrando o marcador `covers` no pytest), coloque-a dentro
  de `.phoenix/evals/`;
- o gate não pode deixar artefatos no código da equipe (ex.: em Python, `PYTHONDONTWRITEBYTECODE=1` e
  `-p no:cacheprovider`); confirme com `git status` depois de rodá-lo;
- "nenhum eval encontrado" deve passar (ex.: código 5 do pytest), para o overlay funcionar antes do
  primeiro `/extrair-spec`;
- opcional: um gate que rode a suíte da equipe, se o usuário quiser que ela também bloqueie.
- **Não** mexa em CI da equipe, `.gitignore`, hooks de git ou manifestos. O CI de `.phoenix/` já roda os
  gates fixos; o pre-commit local foi instalado (ou explicado) pelo `acoplar.py`.

### O4. Provar que funciona
- `bash .phoenix/scripts/gates.sh` termina com `GATES OK (overlay)`;
- um eval temporário que falha deixa os gates vermelhos (apague-o depois);
- `git status` do projeto da equipe continua sem nenhum arquivo novo.

### O5. Fechar
- Commit **só em `.phoenix/`**: `git -C .phoenix commit` com `chore: configura overlay (<stack>)`.
- Sugira o próximo passo: `/extrair-spec <modulo>` para o primeiro módulo que o usuário quer proteger.
