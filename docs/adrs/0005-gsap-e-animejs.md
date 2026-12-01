# ADR 0005: GSAP e Anime.js, com escolha por projeto

Status: proposto · Data: 01/12/2026

## Contexto

A GSAP é a biblioteca de animação mais completa (timelines, SplitText, MorphSVG) e é gratuita para uso comercial desde 2025, mas a licença é proprietária ("Standard No Charge") e a Webflow pode alterá-la. A Anime.js v4 é MIT e cobre a maior parte dos casos. A HyperFrames aceita as duas por adapters.

## Decisão

- O Visier suporta as duas. O Produtor escolhe por projeto, com estas regras:
  - **GSAP** quando o projeto pede animação de texto por letra ou palavra (SplitText), morfologia de formas (MorphSVG) ou timelines complexas.
  - **Anime.js** quando o usuário exige 100% open source, quando a animação é simples ou quando o template foi escrito para ela.
- A escolha fica registrada na timeline e no perfil do canal.
- A GSAP é instalada via npm como dependência opcional, nunca copiada para o repositório. O README informa a licença dela.
- Cada template declara o motor que usa. Templates do catálogo oficial devem ter versão em Anime.js sempre que possível.

## Consequências

- Duas skills de animação para manter (`tool-gsap`, `tool-animejs`).
- O Visier continua utilizável se a licença da GSAP mudar.
