# ADR 0002: Render híbrido: FFmpeg para o vídeo, HyperFrames para o motion

Status: aceito · Data: 01/12/2026

## Contexto

Motion graphics de qualidade (GSAP, Anime.js, Lottie, Three.js) rodam num navegador. A HyperFrames (Apache 2.0) renderiza HTML animado em vídeo de forma determinística, posicionando cada frame num Chrome headless e codificando com FFmpeg. Renderizar o vídeo inteiro no navegador seria lento: uma captura por frame de todo o footage.

## Decisão

- O footage (cortes, zooms, reenquadramento, legendas ASS, áudio) é processado só pelo FFmpeg.
- A HyperFrames renderiza apenas as camadas animadas (títulos, lower thirds, cards, gráficos, legendas premium), como clipes curtos com duração exata.
- O FFmpeg compõe as camadas sobre o footage numa única codificação final.
- Formato preferido das camadas: vídeo com canal alpha (WebM VP9 ou ProRes 4444) ou sequência PNG.
- A versão da HyperFrames é fixada e só muda com testes de regressão.

## Verificação (01/12/2026)

A saída com canal alpha foi confirmada na prática: `hyperframes render --format webm` gera VP9 com `ALPHA_MODE=1`, e o FFmpeg compõe a camada sobre o footage decodificando com `libvpx-vp9`. A HyperFrames também gera MOV ProRes 4444 e sequência PNG RGBA. Os planos B (chroma ou footage dentro do HTML) ficam só como contingência. Detalhes em `docs/skills/survey.md`.

Em máquinas sem GPU, o render usa `--no-browser-gpu`, porque a detecção automática travou a captura no ambiente de teste.

## Consequências

- O custo de navegador fica proporcional à duração das animações, não do vídeo.
- PCs sem Node continuam editando vídeo; só perdem motion graphics (legendas ASS continuam disponíveis).
