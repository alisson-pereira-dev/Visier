# Guia rápido

## 1. Instalar

> **Uma pasta sua, separada do repositório.** Quem usa o Visier cria uma pasta de trabalho (por exemplo, `meus-videos`) e roda o `visier install` lá dentro. A pasta do repositório do Visier é só para desenvolvimento: se você rodar o install nela, ele mostra um aviso.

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

Pode rodar `visier install` de novo quando quiser, inclusive depois de `pipx upgrade visier`: ele só faz o que falta. Use `visier install --check` para ver o que falta sem mudar nada e `--force` para refazer tudo.

### Perfil de hardware

O perfil (`leve`, `padrao` ou `completo`) escolhe o modelo de transcrição. A ordem é: `--perfil` na linha de comando, depois `hardwareProfile` no `visier.config.json`, depois o automático. O `visier doctor` mostra qual está valendo, por exemplo `Profile: leve (config)`. O `visier install --perfil leve` só grava o perfil no config se ele ainda estiver `auto`; uma escolha anterior não é sobrescrita, e o install avisa. `--model` na transcrição continua mandando em tudo.

### Se algo falhar

Cada etapa do install que falha aparece como `✗ <etapa>: <mensagem e comando>`, as outras seguem, e o comando sai com código 1. Um programa que não está instalado (`npm`, `git`) só deixa a etapa como `skipped`. Para ver o traceback completo, rode com `--debug` (`visier --debug install`).

### Atualizações dos agentes, comandos e skills

O `visier install` guarda em `.claude/.visier-manifest.json` o hash de cada arquivo que copiou. É assim que ele separa o que você editou do que não editou:

| Situação do arquivo em `.claude/` | O que o install faz |
| --- | --- |
| não existe | copia |
| você não editou e o pacote tem versão nova | atualiza e mostra `updated: <arquivo>` |
| você editou | mantém o seu e grava a versão nova ao lado, como `<arquivo>.new` (`kept (edited by you): ...`) |
| já está igual ao pacote | nada |
| saiu do pacote | não apaga; mostra `no longer shipped: <arquivo>` |

Para adotar uma versão nova de um arquivo editado, compare com o `.new` (por exemplo com `git diff --no-index`), junte o que quiser e apague o `.new`. Se preferir a versão do pacote inteira, rode `visier install --overwrite-edited`: **isso substitui as suas edições**. O `--force` nunca sobrescreve arquivos editados.

Sem o manifesto (por exemplo, numa instalação anterior a ele), todo arquivo diferente do pacote conta como editado e nada é sobrescrito; o manifesto é criado só com os arquivos idênticos ao pacote.

**Git:** o `.claude/.visier-manifest.json` é estado local da instalação, e você não precisa versioná-lo. Se versionar `.claude/`, acrescente ao `.gitignore`:

```
.claude/.visier-manifest.json
.claude/**/*.new
```

## 2. Colocar o material

```
workspace/input/aula.mp4            vídeo bruto
workspace/input/aula.srt            legenda (opcional: pula a transcrição se estiver sincronizada)
workspace/input/aula.roteiro.md     roteiro (opcional: ajuda a escolher a melhor tomada)
workspace/assets/...                logo, fontes, imagens, B-roll, música (veja o guia de assets)
```

O `visier status` lista o que ele encontrou em `workspace/input/`.

**Vários vídeos.** Cada vídeo solto em `workspace/input/` vira um pacote (um projeto) próprio, com o nome do arquivo; legenda e roteiro com o mesmo nome entram no pacote dele. Para editar vários vídeos **juntos, como um projeto só**, ponha-os numa subpasta, por exemplo `workspace/input/meu-curso/` com `parte1.mp4` e `parte2.mp4`: a subpasta é o pacote. Se houver dois ou mais vídeos soltos, o `visier status` mostra uma dica (`Tip: ...`) lembrando disso. Para apontar um pacote, use o nome dele (`visier estimate aula`), o caminho da subpasta ou, se só existir um pacote, a própria pasta `workspace/input`.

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
