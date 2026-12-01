# Spec 013: Visier Studio

Status: implementada (MVP 0.1) · ADRs: 0011

## Objetivo

Uma interface web local e leve para acompanhar o trabalho da equipe e navegar pelo workspace, sem renderizar e sem gastar tokens.

## Áreas

### Job (acompanhamento)

| Painel | Mostra | Fonte |
| --- | --- | --- |
| Player | Proxy tocando a timeline: pula cortes, simula zooms e reenquadramento, sobrepõe legendas e motion | proxy, `timeline/` |
| Timeline | Trilhas de vídeo, B-roll, motion, legenda e áudio; keyframes como marcadores; forma de onda | `timeline/` |
| Transcrição | Texto com trechos cortados riscados; clique leva ao ponto | `transcript/`, `timeline/` |
| Atividade | Agente ativo, etapa, tokens gastos x estimados, tempo restante, nível do portão | `job.json`, logs |
| Revisão | Apontamentos do Revisor na timeline, com a evidência | `review/` |
| Versões | Comparação lado a lado de duas versões e diferença da timeline | `output/`, `timeline/` |

### Biblioteca (workspace)

- **Entradas:** vídeos, legendas e roteiros de `input/`, agrupados por pacote, com player, leitura de legenda e de roteiro e status de cada job.
- **Assets:** grade com miniaturas e filtros por tipo; prévia de imagem, vídeo, forma de onda de áudio, Lottie animado, overlay sobre fundo xadrez; alertas do scan e licença de cada item.
- **Templates:** catálogo com `preview.mp4`, parâmetros e formatos suportados.
- **Transcrições, legendas e roteiros:** leitura com busca de texto em todo o workspace; clique abre o vídeo no ponto.
- **Saídas:** todas as versões em `output/`, com manifesto e relatório de QA.

## Requisitos

1. Servidor Python mínimo, só em `localhost`, iniciado com `visier studio`; abre o navegador automaticamente.
2. Página estática, sem build obrigatório; dependências de front-end só com licença permissiva.
3. Atualização ao vivo por Server-Sent Events quando arquivos do workspace mudam.
4. Somente leitura no v1: nenhum endpoint escreve no workspace.
5. Miniaturas, formas de onda e índices de busca vêm do cache gerado no scan e na ingestão; o Studio não processa mídia pesada.
6. Legendas ASS no navegador por libass em WebAssembly (licença a confirmar) ou conversão simplificada para WebVTT na prévia.
7. Motion na prévia: vídeo da camada já renderizada ou, se ainda não houver, o preview da HyperFrames.
8. Indicação visível de que a prévia é aproximada e o render final é a referência.
9. Funciona bem com um workspace de milhares de arquivos (paginação e carregamento sob demanda).

## Fases

- **v1 (MVP):** tudo acima, somente leitura.
- **v2:** aprovar portões e estimativas, aprovar ou reprovar a revisão, comentar num timecode (vira instrução para o Produtor).
- **v3:** ajustes leves (mover corte, trocar B-roll, editar texto de tela), sempre validados pela timeline.

## Critérios de aceite

- Com um job rodando, o Studio usa menos de 5% de CPU em repouso na máquina de referência.
- Uma mudança na timeline aparece no Studio em até 2 s.
- A busca por uma palavra encontra todas as ocorrências em transcrições, legendas e roteiros do workspace.

## Implementação (0.1)

v1 implementada em `studio.py` e `studio/index.html`: acompanhamento do job e biblioteca, somente leitura, SSE, range requests, busca. v2 e v3 ficam para as próximas fases.
