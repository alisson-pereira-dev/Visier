# ADR 0012: Execução local e originais somente leitura

Status: proposto · Data: 01/12/2026

## Decisão

- Todo o processamento roda na máquina do usuário. Não há telemetria.
- Rede só para: instalação, download de modelos e integrações opcionais ativadas pelo usuário (Pexels, Pixabay).
- `workspace/input/` e `workspace/assets/` são somente leitura para o motor e os agentes. Correções geram cópias em cache, ligadas ao original por hash.
- Agentes escrevem apenas em `workspace/jobs/<id>/` e `workspace/output/`.
- Nenhuma skill ou script contém comandos destrutivos fora dessas pastas. A CI verifica.
- O Studio escuta só em `localhost`.

## Consequências

- Uso de disco maior (proxies e cópias); compensado por limpeza de cache com `visier clean`.
- O usuário pode editar material sensível sem que ele saia da máquina, além do texto que o próprio agente envia ao modelo.
