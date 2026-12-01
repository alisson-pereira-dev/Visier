# Spec 008: Motion graphics e templates

Status: implementada (MVP 0.1) · ADRs: 0002, 0005, 0009

## Objetivo

Motion graphics de qualidade profissional por meio de templates parametrizáveis, no espírito dos templates de After Effects, mas abertos, responsivos e preenchidos por agentes.

## Estrutura de um template

```
templates/<categoria>-<nome>/
├── template.json   manifesto
├── index.html      composição HyperFrames
├── preview.mp4     prévia curta
└── README.md       quando usar, variações, limitações
```

`template.json` declara: id, nome, categoria, versão, autor, licença, motor (`gsap` ou `animejs`), formatos suportados, duração mínima e máxima, parâmetros tipados (texto com limite de caracteres, cor, fonte, número, mídia), slots de layout aceitos e custo de render estimado por segundo.

## Categorias iniciais

Lower thirds, títulos e aberturas, transições, call-outs e setas, contadores e números, gráficos animados, shapes animados (SVG e Lottie), molduras sociais, legendas premium, telas finais.

## Requisitos

1. Templates nunca fixam cores, fontes ou posições: recebem do brand kit e do motor de layout.
2. Cada parâmetro de texto tem limite de caracteres; o motor recusa valores que estourariam o layout e sugere encurtar.
3. Responsividade: cada template funciona nos formatos que declara, verificado por teste visual.
4. Animações são seekable (posicionáveis em qualquer frame), requisito da HyperFrames para render determinístico.
5. Lottie exportado do After Effects (Bodymovin) pode ser usado como shape animado ou como template.
6. O Motion designer escolhe e parametriza templates; composições livres são permitidas, mas passam pelos mesmos validadores.
7. O Diretor de arte aprova a seleção e os parâmetros antes do preview.
8. Blocos do registro da HyperFrames são avaliados pelos critérios da spec 015 antes de virar template.
9. `visier template list | preview | new | validate`; `new` gera o esqueleto com manifesto e testes.
10. Validação do catálogo: licença declarada, preview presente, responsividade testada, render dentro do custo declarado, sem dependências externas em tempo de render (fontes e scripts locais).

## Critérios de aceite

- Dez templates iniciais, um por categoria, em 9:16 e 16:9, com versão Anime.js.
- Um mesmo template renderizado com dois brand kits diferentes gera resultados coerentes com cada marca.
- `visier template validate` reprova um template com cor fixa no código.

## Questões abertas

- Suporte a canal alpha na saída da HyperFrames (ADR 0002).
- Formato de distribuição do catálogo comunitário (repositório separado ou pasta no principal).

## Implementação (0.1)

Implementada em `motion.py`, `motion/` e `templates/` (10 templates, cada um com versões Anime.js e GSAP, `preview.mp4` e README). Saída com alpha confirmada. Ainda não há template de Lottie nem de legenda premium.
