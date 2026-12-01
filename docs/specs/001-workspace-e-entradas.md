# Spec 001: Workspace e entradas

Status: implementada (MVP 0.1) · ADRs: 0012, 0013

## Objetivo

Definir onde o usuário coloca o material, como o Visier agrupa entradas em jobs e onde cada artefato é gravado.

## Estrutura

```
workspace/
├── input/        vídeos, legendas, roteiros (somente leitura)
├── assets/       materiais do usuário (somente leitura; spec 010)
├── profiles/     perfis de canal (spec 005)
├── jobs/<id>/    tudo o que um job gera, exceto o resultado final
├── output/       resultados finais, versionados
└── .visier/      catálogo de assets, miniaturas e índices de busca
```

Dentro de cada job:

```
jobs/<id>/
├── job.json          estado, etapas, orçamento, livro-caixa, checkpoints
├── media_index.json  probe, cenas, silêncio, loudness, rostos (spec 004)
├── transcript/       palavras com tempo (disco) + versão compacta (LLM)
├── highlights.json   mapa de destaques
├── direction.md      brief do Diretor
├── art.json          decisões do Diretor de arte para o job
├── script.json       narrativa do Roteirista
├── strategy.md       plano do Planejador viral
├── timeline/         timeline.v1.json, timeline.v2.json...
├── motion/           composições e camadas renderizadas
├── review/           review.v1.json...
├── cache/            proxies, áudio extraído, cópias corrigidas
└── logs/
```

## Requisitos

1. **Tipos de entrada:** vídeo (MP4, MOV, MKV, WebM), legenda (SRT, VTT, ASS), roteiro (TXT, MD, DOCX, PDF).
2. **Agrupamento:** uma subpasta de `input/` é um pacote. Fora de subpastas, arquivos com o mesmo nome base formam um pacote (`aula3.mp4`, `aula3.srt`, `aula3.roteiro.md`). Arquivos soltos sem par são jobs próprios.
3. **Ambiguidade:** dois vídeos e uma legenda no mesmo pacote, por exemplo, geram uma pergunta ao usuário, nunca um palpite.
4. **Múltiplos vídeos num pacote:** tratados como câmeras ou partes do mesmo conteúdo; a ordem segue o nome do arquivo ou o horário de gravação, e o usuário confirma.
5. **Modos por combinação:**

| Entrada | Modo |
| --- | --- |
| Vídeo | Edição completa |
| Vídeo + legenda | Edição completa usando a legenda alinhada como transcrição |
| Vídeo + roteiro | Edição completa com referência de roteiro e seleção de melhor tomada |
| Só roteiro | Pré-produção: plano de gravação e lista de B-roll |
| Só legenda | Rejeitado, salvo se o pedido for estilizar a legenda de um vídeo já presente |

6. **Identidade do job:** `<data>-<nome-base>-<hash curto>`. Reabrir o mesmo material reaproveita o cache pelo hash.
7. **Somente leitura:** o motor abre `input/` e `assets/` apenas para leitura.
8. **Saída:** `output/<nome-base>/<nome-base>.<plataforma>.v<n>.mp4` mais um `manifest.json` com versão da timeline, presets e licenças usadas.

## Critérios de aceite

- Cada combinação da tabela de modos tem teste com amostras.
- Um pacote ambíguo nunca inicia um job sem resposta do usuário.
- Nenhum teste encontra escrita em `input/` ou `assets/`.

## Fora de escopo

Importação direta de plataformas (YouTube, Twitch). O usuário baixa o arquivo.

## Questões abertas

- Convenção exata de sufixos para roteiro (`.roteiro.md`, `.script.md` ou ambos).

## Implementação (0.1)

Implementada em `engine/visier/workspace.py` e `job.py`. Agrupamento por subpasta e por nome base, modos, perguntas em caso de ambiguidade (`problems`), job reaproveitado pelo mesmo material. O catálogo e índices ficam em `workspace/.visier/`; perfis em `workspace/profiles/`. Convenção de roteiro aceita: `.roteiro.*` e `.script.*`.
