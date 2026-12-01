# Spec 009: Sistema de layout

Status: implementada (MVP 0.1) · ADRs: 0009

## Objetivo

Garantir que todo texto e gráfico fique legível, alinhado a um grid e fora das zonas cobertas pelas plataformas, sem depender do LLM acertar coordenadas.

## Camadas

1. **Documento de referência** `docs/layout-system.md` (Visier Layout System): regras e números, cada um com fonte. Produzido pela pesquisa da skill `craft-layout`.
2. **Motor de layout** (`engine/layout/`): resolve slots em pixels.
3. **Skill `craft-layout`**: como escolher slots, tamanhos e hierarquia. Carregada pelo Diretor de arte, Motion designer, Legendador e Editor.
4. **Validador** no QA: confere o render real.

## Entradas do motor de layout

Formato e resolução, plataforma de destino, grid do formato, escala de espaçamento, escala tipográfica, áreas seguras (de ação, de gráficos e da interface da plataforma) e posição de rostos no intervalo do elemento.

## Slots iniciais

`title-center`, `title-top`, `lower-third-left`, `lower-third-right`, `caption-bottom`, `caption-center`, `callout-left`, `callout-right`, `corner-top-left`, `corner-top-right`, `endscreen-main`, `fullscreen-card`. Cada slot define âncora, colunas ocupadas, alinhamento e tamanhos tipográficos permitidos, por formato.

## Regras

| Regra | Verificação |
| --- | --- |
| Área segura | Caixa do elemento dentro da área de gráficos e fora das zonas de interface da plataforma |
| Grid | Bordas alinhadas às colunas e à linha de base do formato |
| Espaçamento | Distâncias são múltiplos da unidade base |
| Tipografia | Tamanho ≥ mínimo relativo à altura do quadro; no máximo 2 famílias e 3 tamanhos por vídeo |
| Contraste | Contraste medido entre texto e fundo real, frame a frame, ≥ limiar; se faltar, aplica caixa, sombra ou contorno do brand kit |
| Rostos | Elemento não cobre a caixa do rosto ampliada por margem |
| Leitura | Tempo na tela ≥ tempo de leitura do texto |
| Sobreposição | Elementos não colidem entre si |
| Dinâmica | Limite de elementos animando ao mesmo tempo; easing coerente com o perfil |
| Fotossensibilidade | No máximo 3 flashes por segundo |
| Cor | Paleta do brand kit; checagem de daltonismo em pares críticos |

## Requisitos

1. O motor recusa um slot que não existe para o formato e sugere alternativas.
2. Quando um rosto ocupa o slot pedido, o motor move para o slot alternativo declarado ou reporta conflito.
3. O validador analisa o render de preview, não só a timeline, porque contraste depende do vídeo real.
4. Cada violação gera evidência: timecode, frame com a caixa do elemento desenhada e a regra violada.
5. Números do layout (margens por plataforma, mínimos tipográficos, contraste) ficam em `presets/layout/` com fonte e data de verificação, para atualização quando as plataformas mudarem a interface.

## Critérios de aceite

- Um texto longo pedido em `title-center` em 9:16 é reduzido dentro da escala ou recusado, nunca vaza.
- Uma amostra com fundo branco força a aplicação de caixa no texto branco.
- O validador detecta um texto colocado à força sobre a zona de botões do TikTok.

## Questões abertas

- Números iniciais de áreas seguras por plataforma (pesquisa nas documentações oficiais; mudam com frequência).

## Implementação (0.1)

Implementada em `layout.py` e `docs/layout-system.md`: slots, grid, áreas seguras, zonas de interface, faces, escala tipográfica com redução até o mínimo legível, colisões entre legendas e gráficos (validador) e checagem de layout no QA. Contraste: a função WCAG existe; a medição sobre o vídeo real frame a frame fica para a fase 2.
