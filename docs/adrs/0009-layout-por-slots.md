# ADR 0009: Layout por slots nomeados

Status: proposto · Data: 01/12/2026

## Contexto

LLMs erram coordenadas com frequência: textos fora da área segura, sobre rostos, sob a interface das plataformas ou com tamanho ilegível. Cada formato (9:16, 1:1, 16:9) e cada plataforma tem zonas diferentes.

## Decisão

- Agentes nunca escrevem coordenadas. Escolhem um slot nomeado (por exemplo `title-center`, `lower-third-left`, `caption-bottom`) e, opcionalmente, um tamanho da escala tipográfica.
- O motor de layout resolve o slot para pixels a partir de: formato, resolução, plataforma de destino, grid, áreas seguras e posição de rostos no trecho.
- Templates de motion recebem as posições resolvidas como parâmetros; não calculam o próprio layout.
- O validador de layout roda no QA e reprova violações com timecode e evidência (spec 009).
- As regras e números vêm do documento `docs/layout-system.md`, produzido pela pesquisa da skill `craft-layout`, com fonte para cada valor.

## Consequências

- O motor de layout é uma peça central e testável isoladamente.
- Composições livres (fora dos slots) exigem extensão explícita do sistema, não exceção pontual.
