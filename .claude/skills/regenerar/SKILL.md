---
name: regenerar
description: Teste da deleção — apaga a implementação de um módulo e a reescreve usando só spec, ADRs e evals. Revela requisitos implícitos que faltam na spec. Use quando o usuário pedir para regenerar ou testar a regenerabilidade de um módulo.
argument-hint: "[modulo]"
disable-model-invocation: true
---

# /regenerar

Módulo: $ARGUMENTS

## Onde estão os arquivos
- Se existir `.phoenix/overlay` na raiz do projeto: **modo overlay**. A raiz Phoenix `<P>` é `.phoenix/`
  (repositório privado do usuário) e valem também as regras de `.phoenix/CLAUDE.overlay.md`.
- Caso contrário: **modo completo**. `<P>` é a raiz do projeto.

Os caminhos `spec/`, `evals/`, `decisions/`, `scripts/` e `.phoenix-state/` abaixo são relativos a `<P>`.

No modo overlay, a branch abaixo fica no repositório da equipe, mas é **só local**: nunca faça push
dela nem abra PR. A spec continua em `.phoenix/`.

## 1. Preparar
- Exija working tree limpa (`git status`, e no overlay também `git -C .phoenix status`). Se não estiver, pare e avise.
- Crie a branch `regen/<modulo>-<AAAAMMDD>`.
- Leia `spec/<modulo>.md`. As seções `## Implementação` (o que apagar) e `## Interface pública`
  (o que preservar) precisam estar preenchidas; se não estiverem, pare e peça ao usuário.

## 2. Apagar
- Remova os arquivos listados em `## Implementação` e os unit tests correspondentes.
- **Mantenha** tudo que outros módulos usam (contratos, tipos compartilhados, interfaces).
- Commit: `regen(<modulo>): remove implementação`.

## 3. Reescrever às cegas
- Use **somente**: `spec/<modulo>.md`, ADRs citadas, `evals/<modulo>/`, a interface pública e
  o que outros módulos expõem.
- **Não** leia a versão apagada (nem `git show`, `git log -p`, `git diff` com o commit anterior).
- Implemente e rode `bash scripts/gates.sh` até ficar verde ou até ficar claro que falta informação.

## 4. Relatório
Apresente ao usuário:
- se passou em todos os gates;
- comparação de tamanho (`git diff --stat main`);
- **lacunas encontradas**: tudo que você teve que adivinhar porque a spec não dizia. Para cada
  uma, proponha um item novo de spec (sem editar a spec — isso entra via `/mudanca`);
- se algum eval pareceu testar detalhe interno em vez de comportamento.

Esta é a única branch do fluxo (o resto é trunk-based na `main`). Não faça merge. O usuário decide entre: aceitar a nova implementação, descartar a branch,
ou rodar `/mudanca` com as lacunas encontradas e regenerar de novo.
