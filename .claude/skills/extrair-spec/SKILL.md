---
name: extrair-spec
description: Gera spec e evals de caracterização para um módulo que já existe sem spec ("a spec pode vir depois"). Use quando o usuário quiser trazer código existente para o processo Phoenix.
argument-hint: "[modulo]"
disable-model-invocation: true
---

# /extrair-spec

Módulo: $ARGUMENTS

Objetivo: descobrir o que o código **promete hoje** e transformar em spec + evals, sem mudar comportamento.

## 1. Levantamento (sem editar nada)
- Leia o código do módulo, seus testes, os pontos que o chamam e `git log` dos arquivos
  (mensagens de commit revelam bugs corrigidos = requisitos escondidos).
- Procure conhecimento implícito: validações, retries, timeouts, tratamentos de erro, casos especiais.
  Cada um deles é candidato a item da spec.

## 2. Separar intencional de acidental
Monte uma lista de comportamentos observados e classifique cada um:
- **intencional** → vira item da spec;
- **acidental / duvidoso** → pergunte ao usuário antes de incluir.

Apresente a lista e espere a resposta do usuário sobre os duvidosos.

## 3. Escrever
- `spec/<modulo>.md` a partir de `spec/_template.md`, preenchendo `## Implementação` e `## Interface pública`.
- Evals de caracterização em `evals/<modulo>/`, pela interface pública, declarando `covers`.
  Aqui os evals **devem passar** contra o código atual — eles congelam o comportamento existente.
- Unit tests que protegem regra de negócio → leve a verificação para `evals/` e cite o ID.
- ADR só para decisões cujo motivo você encontrou (commit, comentário, usuário). Não invente motivos.

## 4. Verificar e parar
- `bash scripts/gates.sh` verde.
- Escreva `aguardando-revisao` em `.phoenix-state/fase`.
- Apresente: itens da spec, evals criados, itens marcados `<!-- manual -->` (com seus roteiros) e por quê.
- Peça aprovação. Após aprovar: apague `.phoenix-state/fase` e faça um commit `spec(<modulo>): extrai spec`.
