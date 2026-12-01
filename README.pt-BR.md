# Visier

**Uma equipe de edição de vídeo open source para o seu agente de código.**

O Visier transforma o Claude Code numa equipe de produção: um produtor que orquestra agentes especializados (diretor, roteirista, editor, motion designer, diretor de arte, revisor e outros), apoiados em skills pesquisadas a fundo e num motor local otimizado sobre FFmpeg, faster-whisper e HyperFrames.

Coloque vídeos brutos, legendas ou roteiros em `workspace/input/`. Receba vídeos editados, legendados e animados em `workspace/output/`. Num PC comum.

> Status: planejamento. Veja [docs/PRD.md](docs/PRD.md).

## Princípios

- **Os agentes planejam, o motor executa.** Toda edição é uma `timeline.json` validada, nunca FFmpeg cru escrito por um LLM.
- **Estimar antes de gastar.** Tempo, tokens e disco aparecem antes de qualquer job grande. Uma live de 8 horas pede confirmação.
- **O LLM nunca assiste ao vídeo.** Ele lê transcrições compactas e folhas de contato; o trabalho pesado roda localmente e de graça.
- **Layout por grid, não por palpite.** O texto vai para slots nomeados; o motor calcula posições seguras e legíveis.
- **Tudo é revisado.** Um agente revisor confere a qualidade técnica e narrativa com evidências.
- **Núcleo realmente aberto.** MIT, só com dependências permissivas. Bibliotecas com licença proprietária ficam opcionais.

## Licença

MIT. Ferramentas de terceiros mantêm suas próprias licenças. O FFmpeg é instalado pelo gerenciador de pacotes do sistema, não vem embutido.
