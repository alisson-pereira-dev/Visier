# Spec 007: Legendas

Status: implementada (MVP 0.1) · ADRs: 0002, 0009

## Objetivo

Legendas legíveis, bonitas e corretas, rápidas de renderizar em qualquer PC.

## Caminhos de render

| Tipo | Motor | Uso |
| --- | --- | --- |
| Padrão | ASS via libass (filtro do FFmpeg) | Maioria dos casos, inclusive karaokê palavra a palavra; custo quase zero |
| Premium | HyperFrames | Efeitos que o ASS não faz bem (física, máscaras complexas, emojis animados) |

## Requisitos

1. Presets nomeados (por exemplo `clean`, `bold-highlight`, `karaoke`, `minimal`) definidos em `presets/captions/`, com fonte, tamanho relativo, cores, contorno, sombra e animação.
2. Cores e fontes vêm do brand kit quando existe.
3. Quebra de linha por regras de legibilidade: limite de caracteres por linha e de linhas por bloco, quebra em pontos naturais da frase, sem deixar palavra solta.
4. Tempo mínimo e máximo de exibição por bloco, derivado da velocidade de leitura.
5. Posição sempre por slot (`caption-bottom`, `caption-center`, etc.) respeitando áreas seguras da plataforma e rostos (spec 009).
6. Destaque de palavra-chave por cor ou escala, escolhido pelo Roteirista ou pelo Legendador.
7. Revisão ortográfica e de nomes próprios a partir de um glossário do perfil do canal.
8. Exportação de SRT e VTT junto com o vídeo, para upload nas plataformas.
9. Legenda fornecida pelo usuário pode ser só estilizada, sem retranscrição.

## Critérios de aceite

- Nenhum bloco viola os limites de linha, caracteres ou tempo do preset.
- O validador de layout aprova as legendas em todos os formatos.
- Uma amostra de 60 s com karaokê renderiza na máquina de referência em menos tempo que a própria duração.

## Questões abertas

- Os valores exatos (caracteres por linha, tempo de leitura) saem da pesquisa de `craft-captions`, com base nos guias da Netflix e da BBC adaptados para vídeo vertical.

## Implementação (0.1)

Implementada em `captions.py` com 5 presets (`presets/captions/`), karaokê, destaque de palavra e de palavra-chave, SRT e VTT. Legendas premium (HyperFrames) ficam para a fase 2.
