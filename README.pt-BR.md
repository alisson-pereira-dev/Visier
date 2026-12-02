# Visier

[![CI](https://github.com/alisson-pereira-dev/Visier/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/alisson-pereira-dev/Visier/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.13-blue)
![Platforms](https://img.shields.io/badge/platforms-Linux%20%7C%20macOS%20%7C%20Windows-lightgrey)

**Uma equipe de edição de vídeo open source para o seu agente de código.**

O Visier transforma o Claude Code numa equipe de produção: um Produtor que orquestra 13 agentes especializados (diretor, diretor de arte, roteirista, editor, motion designer, legendador, sonoplasta, curador de B-roll, revisor e outros), apoiados em skills pesquisadas e num motor local sobre FFmpeg, faster-whisper e HyperFrames.

Coloque vídeos brutos, legendas ou roteiros em `workspace/input/`. Receba vídeos editados, legendados e animados em `workspace/output/`. Num PC comum, sem nuvem e sem custo extra.

Guia rápido: [docs/pt-BR/guia-rapido.md](docs/pt-BR/guia-rapido.md) · Guia de assets: [docs/pt-BR/guia-de-assets.md](docs/pt-BR/guia-de-assets.md)

## O que ele faz

- **Corta vídeo falado**: remove silêncios e vícios, corta sem quebrar palavras, escolhe a melhor tomada a partir do roteiro, com perfis de ritmo.
- **Reenquadra** de 16:9 para 9:16 seguindo o rosto; punch-ins e movimentos Ken Burns com keyframes e easing.
- **Legendas** a partir da transcrição, já respeitando os cortes: cinco estilos, incluindo karaokê e destaque de palavra; exporta SRT e VTT.
- **Motion graphics** com 10 templates (lower thirds, títulos, callouts, contadores, gráficos, telas finais...) renderizados pela HyperFrames com Anime.js ou GSAP, sempre na identidade da sua marca.
- **Diagramação por grid**: o texto vai para posições nomeadas; o motor mantém tudo dentro das áreas seguras, longe da interface das plataformas e dos rostos, e recusa texto que não cabe.
- **Áudio**: loudness em duas passagens no alvo da plataforma, música que abaixa sob a fala, cortes sem estalo.
- **Estimativa antes de gastar**: tempo, tokens e disco de cada job, com níveis verde, amarelo e vermelho. Uma live de 8 horas pergunta antes e oferece uma passagem local sem tokens.
- **Revisão com evidências**: QA automático (loudness, frames pretos, layout, legendas, licenças) e um agente revisor com checklist narrativo.
- **Visier Studio**: visualizador web local e leve para acompanhar a edição, a timeline, a transcrição com cortes riscados e o trabalho da equipe, e para navegar por vídeos, assets, templates e saídas.

## Instalação

Requisitos: Python 3.11+, FFmpeg (com libx264, libass e libvpx). Node.js 22+ para motion graphics.

As legendas são queimadas com o filtro `ass` do FFmpeg, então o build precisa da **libass**. O `visier doctor` confere.

| Sistema | FFmpeg com libass |
| --- | --- |
| macOS | `brew install ffmpeg-full` e ponha `$(brew --prefix ffmpeg-full)/bin` no início do `PATH` (a fórmula é keg-only). A fórmula `ffmpeg` comum não tem libass. |
| Linux | `sudo apt install ffmpeg` (Debian/Ubuntu), ou qualquer build com libass |
| Windows | um build "full": `winget install Gyan.FFmpeg` (gyan.dev) ou BtbN |

```bash
# macOS / Linux
sh install.sh meu-canal
# Windows (PowerShell)
.\install.ps1 -Project meu-canal
```

Ou manualmente: `pipx install "visier[full]"`, depois `visier install` e `visier doctor` na pasta do projeto.

### Use numa pasta sua

O Visier trabalha numa **pasta de trabalho separada**, que você cria para os seus vídeos. Este repositório é só para desenvolver o próprio Visier: não rode o `visier install` dentro dele (ele avisa se você rodar).

```bash
mkdir meus-videos && cd meus-videos
visier install        # cria workspace/, os agentes e o visier.config.json aqui mesmo
```

Abra o Claude Code nessa pasta e ponha os vídeos em `workspace/input/`.

Rodar o instalador de novo é seguro. O `visier install` confere cada etapa, faz só o que falta e nunca sobrescreve arquivos que você editou em `.claude/`. O `visier install --check` mostra o que falta sem alterar nada (código de saída 1 se faltar uma etapa obrigatória), e o `--force` refaz todas as etapas.

## Uso

Abra o Claude Code na pasta do projeto:

```
/estimar aula           tempo, tokens e disco antes de tudo
/reels aula             edição completa para Instagram Reels
/clipes 10 live         dez clipes de uma gravação longa
/legendas <job> karaoke muda o estilo da legenda
/revisar <job>          revisão técnica e narrativa
/exportar <job> tiktok  render final
```

Acompanhe com `visier studio`. Tudo também funciona sem agente: `visier --help`.

## Status

Versão 0.1.0, MVP. Testado em Linux com FFmpeg 6.1, Python 3.13 e Node 22. O que foi e o que não foi verificado está em `docs/REPORT-0.1.md`.

## Licença

MIT. Ferramentas de terceiros mantêm suas licenças: o FFmpeg é instalado pelo gerenciador do sistema, não vem embutido; a GSAP é gratuita mas não é open source e é opcional (o padrão é o Anime.js, MIT); a HyperFrames é Apache 2.0.
