# Guia rápido

## 1. Instalar

Você precisa de Python 3.11+ e do FFmpeg. Node.js 22+ é opcional (só para motion graphics).

O FFmpeg precisa ter a **libass** (filtro `ass`), usada para queimar as legendas. O instalador cuida disso; se instalar à mão:

- **macOS:** `brew install ffmpeg-full` e ponha `$(brew --prefix ffmpeg-full)/bin` no início do `PATH` (a fórmula é keg-only; a `ffmpeg` comum não tem libass).
- **Linux:** `sudo apt install ffmpeg` (ou qualquer build com libass).
- **Windows:** um build "full": `winget install Gyan.FFmpeg` (gyan.dev) ou BtbN.

O `visier doctor` avisa se faltar.

```bash
# macOS e Linux
curl -fsSL https://raw.githubusercontent.com/alisson-pereira-dev/visier/main/install.sh | sh
# Windows (PowerShell)
irm https://raw.githubusercontent.com/alisson-pereira-dev/visier/main/install.ps1 | iex
```

Ou manualmente:

```bash
pipx install "visier[full]"        # ou: uv tool install "visier[full]"
mkdir meu-canal && cd meu-canal
visier install                      # cria o workspace, os agentes e baixa o modelo de transcrição
visier doctor                       # checa o ambiente e mede a velocidade desta máquina
```

Pode rodar `visier install` de novo quando quiser: ele só faz o que falta e não sobrescreve arquivos que você editou em `.claude/`. Use `visier install --check` para ver o que falta sem mudar nada e `--force` para refazer tudo.

## 2. Colocar o material

```
workspace/input/aula.mp4            vídeo bruto
workspace/input/aula.srt            legenda (opcional: pula a transcrição se estiver sincronizada)
workspace/input/aula.roteiro.md     roteiro (opcional: ajuda a escolher a melhor tomada)
workspace/assets/...                logo, fontes, imagens, B-roll, música (veja o guia de assets)
```

## 3. Pedir a edição no Claude Code

Abra o Claude Code na pasta do projeto e use um comando:

| Comando | O que faz |
| --- | --- |
| `/estimar aula` | mostra tempo, tokens e disco antes de começar |
| `/reels aula` | corte vertical para Reels com a equipe toda |
| `/clipes 10 live` | 10 clipes de uma live longa |
| `/cortar-silencio aula rapido` | só remove silêncios e vícios |
| `/legendas <job> karaoke` | legendas com outro estilo |
| `/motion <job> lower third com meu nome` | gráfico animado |
| `/revisar <job>` | revisão técnica e narrativa |
| `/exportar <job> tiktok` | render final |

Ou peça em linguagem natural: "edita a aula.mp4 num reel de 45 segundos com legenda e meu nome no início".

## 4. Acompanhar

Em outro terminal:

```bash
visier studio
```

Abre `http://127.0.0.1:7788` com o player da edição, a timeline, a transcrição com os cortes riscados, o que cada agente está fazendo, a revisão e a biblioteca de vídeos, assets, templates e saídas.

## 5. Resultado

`workspace/output/<nome>/<nome>.<plataforma>.v<n>.mp4`, com `.srt`, `.vtt`, capítulos (YouTube) e `manifest.json` (o que foi usado e quais assets não têm licença).

## Vídeos longos

Uma live de 8 horas cai no nível vermelho. O Visier mostra o tempo e os tokens estimados e recomenda rodar primeiro só a fase local, que não gasta tokens. Depois você decide, já vendo os capítulos e os melhores momentos.

## Sem agente

Tudo funciona pela linha de comando: `visier --help`.
