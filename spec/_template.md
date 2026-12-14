# <Nome do módulo>

## Intenção
<Uma ou duas frases: que problema resolve, para quem.>

## Comportamentos
- B1: <comportamento observável na fronteira do módulo>

## Invariantes (nunca podem quebrar)
- I1: <regra que vale para qualquer sequência de operações>

## Qualidade
- Q1: <critério não funcional mensurável: latência, custo, privacidade...>

## Fora de escopo
- <o que este módulo deliberadamente NÃO faz>

## Implementação
<Arquivos que materializam este módulo hoje. Descartáveis — usados pelo /regenerar.>
- <caminho/do/arquivo>

## Interface pública
<O que outros módulos e os evals usam deste módulo (funções, endpoints, comandos, eventos).
Preservada pelo /regenerar.>
- <assinatura ou contrato>

## Removidos
<IDs removidos ficam aqui riscados para nunca serem reutilizados.>
<!-- - ~~B3~~ removido em [[0000]] -->

## Referências
- Decisões: <[[0000]]>
- Evals: evals/<modulo>/

<!--
Convenções:
- IDs: B = comportamento, I = invariante, Q = qualidade (crie outras letras se quiser, ex.: A = arquitetura).
  Nunca reutilize um ID.
- Cada item precisa de pelo menos um eval em evals/<modulo>/ com "covers: B1" ou covers("B1").
- Item que só uma pessoa consegue verificar: "<!- - manual - ->" na linha, com o roteiro em
  evals/<modulo>/manual/<ID>.md (modelo: evals/_roteiro-manual.md). Antes, tente reescrever o item
  para que um eval automático consiga verificá-lo.
- Escreva o QUÊ, não o COMO. Nada de nomes de classes, bibliotecas ou frameworks aqui.
-->
