# ADR 0001: Motor em Python sobre FFmpeg

Status: proposto · Data: 01/12/2026

## Contexto

O Visier precisa de um motor que corte, componha, codifique e analise vídeo em qualquer PC, chamado por agentes e pela CLI. As bibliotecas de análise mais validadas (faster-whisper, PySceneDetect, MediaPipe, OpenCV, pysubs2, auto-editor) são Python. O FFmpeg é o padrão de fato para decodificar, filtrar e codificar, com aceleração de hardware.

## Decisão

- O motor é um pacote Python (`engine/`), Python 3.11+, distribuído pelo PyPI e instalado pela CLI.
- Todo processamento de vídeo e áudio é feito pelo FFmpeg, invocado pelo motor com argumentos gerados a partir da timeline. O motor nunca recebe comandos FFmpeg prontos de agentes.
- Bibliotecas Python de vídeo frame a frame (como MoviePy) não fazem parte do caminho de render; podem ser usadas só em ferramentas auxiliares.
- Tipagem estática (mypy), lint e formatação (ruff), testes com pytest.

## Alternativas consideradas

- **Node/TypeScript como motor único:** integraria melhor com a HyperFrames, mas perderia o ecossistema de análise em Python.
- **MoviePy como motor de render:** API simples, mas lento e com reencodificações extras; incompatível com a meta de rodar em qualquer PC.
- **GStreamer:** poderoso, mas com instalação e documentação mais difíceis para usuários comuns.

## Consequências

- O projeto tem dois runtimes (Python e Node). O Node fica restrito ao motion (ADR 0002).
- O desempenho depende de gerar filtergraphs eficientes, o que vira uma área central de testes.
