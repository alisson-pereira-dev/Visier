# ADR 0002: Render híbrido: FFmpeg para o vídeo, HyperFrames para o motion

Status: proposto · Data: 01/12/2026

## Contexto

Motion graphics de qualidade (GSAP, Anime.js, Lottie, Three.js) rodam num navegador. A HyperFrames (Apache 2.0) renderiza HTML animado em vídeo de forma determinística, posicionando cada frame num Chrome headless e codificando com FFmpeg. Renderizar o vídeo inteiro no navegador seria lento: uma captura por frame de todo o footage.

## Decisão

- O footage (cortes, zooms, reenquadramento, legendas ASS, áudio) é processado só pelo FFmpeg.
- A HyperFrames renderiza apenas as camadas animadas (títulos, lower thirds, cards, gráficos, legendas premium), como clipes curtos com duração exata.
- O FFmpeg compõe as camadas sobre o footage numa única codificação final.
- Formato preferido das camadas: vídeo com canal alpha (WebM VP9 ou ProRes 4444) ou sequência PNG.
- A versão da HyperFrames é fixada e só muda com testes de regressão.

## Questão em aberto

A documentação da HyperFrames não confirma saída com canal alpha. Isso será testado na fase 0. Se não houver suporte:

- **Plano B1:** renderizar a camada com fundo de chroma e recortar no FFmpeg (qualidade inferior em bordas e sombras).
- **Plano B2:** para trechos com motion pesado, levar o trecho de footage para dentro do HTML e renderizar o trecho inteiro na HyperFrames.

A decisão final entra num ADR que substitui este, se necessário.

## Consequências

- O custo de navegador fica proporcional à duração das animações, não do vídeo.
- PCs sem Node continuam editando vídeo; só perdem motion graphics (legendas ASS continuam disponíveis).
