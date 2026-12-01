# ADR 0003: Timeline declarativa como contrato central

Status: proposto · Data: 01/12/2026

## Contexto

Quando um LLM escreve comandos FFmpeg diretamente, os erros são difíceis de detectar, o resultado não é reproduzível e não há como revisar, versionar ou visualizar a edição antes do render.

## Decisão

- Toda edição é descrita numa `timeline.json` por job, validada por JSON Schema e por regras semânticas do motor.
- A timeline é o único caminho para o render. Agentes escrevem a timeline; o motor gera os filtergraphs.
- O modelo é inspirado no OpenTimelineIO (OTIO): trilhas, clipes com intervalos de origem, transições, efeitos e marcadores, mais extensões do Visier (slots de layout, legendas, camadas de motion, keyframes com easing).
- O tempo é expresso em segundos racionais ou frames com taxa explícita, para evitar erro acumulado de ponto flutuante.
- A timeline é versionada. Cada render referencia a versão que o gerou.

## Alternativas consideradas

- **Usar o OTIO como formato nativo:** maduro, mas genérico demais para slots de layout e motion; vira formato de exportação (fase 2).
- **Plano em linguagem natural interpretado no render:** mais flexível, porém não verificável.

## Consequências

- O schema é o contrato mais importante do projeto e é definido antes de qualquer código (spec 003).
- O Visier Studio, o Revisor e o export OTIO leem a mesma fonte.
- Mudanças incompatíveis no schema exigem versão nova e migração.
