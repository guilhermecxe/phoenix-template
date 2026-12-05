---
name: iniciar
description: Configura um projeto recém-criado a partir do template Phoenix para a linguagem e a stack escolhidas — gates, CI, convenção de evals e, se o usuário quiser, regras de arquitetura. Use quando scripts/gates.d/ estiver vazio ou o usuário pedir para iniciar/configurar o projeto.
argument-hint: "[descrição do projeto e stack, opcional]"
disable-model-invocation: true
---

# /iniciar

Contexto dado pelo usuário: $ARGUMENTS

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
- Lembre o usuário de trocar `@OWNER` em `.github/CODEOWNERS` e de proteger a branch `main`.
- Commit: `chore: inicia projeto (<stack>)`, com as ADRs no corpo.
- Sugira o próximo passo: `/mudanca <primeira funcionalidade>`.
