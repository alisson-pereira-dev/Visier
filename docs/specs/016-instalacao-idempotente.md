# Spec 016: Instalação idempotente

Status: implementada · ADRs: 0006, 0012 · Estende a [spec 014](014-cli-instalacao-e-comandos.md)

## Objetivo

Rodar `visier install`, `install.sh` ou `install.ps1` quantas vezes for preciso sem reinstalar nada que já está certo e sem sobrescrever o que o usuário editou.

## Regras

1. Cada etapa tem um check que não escreve em disco. A instalação só executa as etapas cujo check encontra algo faltando.
2. Saída por etapa: `✓ <etapa>: already installed (<detalhe>)`, `✓ <etapa>: installed (<detalhe>)`, `→ <etapa>: missing (<detalhe>)`, `- <etapa>: skipped (<motivo>)` ou `✗ <etapa>: <erro>`. Um `→ installing <etapa>` vai para o stderr antes de cada ação.
3. As mensagens ficam juntas no topo de `engine/visier/installer.py`, para tradução.

## Etapas

| Etapa | Check | Obrigatória |
| --- | --- | --- |
| `ffmpeg` | `ffmpeg` e `ffprobe` no PATH e filtro `ass` (libass). O Python só relata; quem instala é o `install.sh` / `install.ps1`. | sim |
| `project` | `visier.config.json`, pastas de `workspace/` e `CLAUDE.md` | sim |
| `claude-files` | cada arquivo de `agents/`, `commands/` e `skills/` empacotado existe no projeto e está atualizado (ver abaixo) | sim |
| `gsap-skills` | `.claude/skills/gsap-core`, `gsap-timeline` e `gsap-performance` existem | não |
| `motion` | `hyperframes`, `animejs` e `gsap` em `motion/node_modules` com a versão do `package-lock.json` | não |
| `whisper-model` | modelo do perfil no cache do Hugging Face (`local_files_only`), sem baixar | não |

Sem Node.js 22+ a etapa `motion` fica `skipped`: a edição continua funcionando.

## Arquivos de `.claude/` e o manifesto

Ao copiar um arquivo, o install grava em `.claude/.visier-manifest.json` o sha256 do arquivo como foi instalado e a versão do Visier: `{"visierVersion": "...", "files": {"agents/director.md": "<sha256>"}}`. A escrita é atômica (arquivo temporário e `os.replace`), e vai por último: uma execução interrompida deixa um manifesto que só afirma de menos. É estado local; não precisa ir para o git.

Por arquivo empacotado, com P = sha256 do empacotado, C = do arquivo do projeto e M = do manifesto:

| Caso | Ação |
| --- | --- |
| não existe no projeto | copia e registra P |
| C == P | nada; registra P se faltar |
| C == M (não foi editado) e C != P | atualiza, registra P e mostra `updated: <arquivo>` |
| C != M, ou sem entrada no manifesto (foi editado) | mantém; grava a versão nova como `<arquivo>.new` e mostra `kept (edited by you): <arquivo> — new version saved as <arquivo>.new` |

- O `.new` só é gravado quando o pacote tem algo novo: se M == P, a versão do pacote é a que foi instalada e não há o que oferecer. Ele não é regravado quando já está igual ao pacote, e é removido quando fica redundante (o arquivo passou a ser igual ao pacote).
- Sem manifesto (instalação anterior a ele, ou manifesto ilegível), tudo que difere do pacote conta como editado. O manifesto é criado só com os arquivos idênticos ao pacote.
- Arquivo que saiu do pacote nunca é apagado: aparece como `no longer shipped: <arquivo>` enquanto existir no disco, e sai do manifesto quando o usuário o apaga.
- `--force` não sobrescreve arquivo editado. `--overwrite-edited` sobrescreve (a edição se perde) e registra o hash novo.
- Com o pacote mais novo, `--check` conta arquivo ausente ou a atualizar como pendência (`→ claude-files: missing (N to update)`, `update available: <arquivo>`, código 1) e não escreve nada. Arquivos editados, `.new` e manifesto não geram pendência.
- Segunda execução sem mudança no pacote não escreve nada: nem arquivos, nem `.new`, nem manifesto.

## Flags

- `--check`: só relata. Não escreve nada, não roda `npm`, `git` nem baixa modelo. Sai com código 1 se faltar uma etapa obrigatória.
- `--force`: refaz todas as etapas (`npm ci`, clone das skills da GSAP, download do modelo, cópia do que falta). Não sobrescreve arquivos editados.
- `--overwrite-edited`: também substitui os arquivos de `.claude/` que o usuário editou.
- `--debug` (global): mostra o traceback em vez da mensagem legível.
- `--json`: o relatório é `{check, force, ok, steps: [{name, required, status, detail, fix, items}], next}`.

## Ferramentas externas e falhas por etapa

- Todo processo externo (`ffmpeg`, `ffprobe`, `npm`, `npx`, `node`, `git`) roda por `engine/visier/exe.py`: `resolve_exe(nome)` usa `shutil.which` (que respeita o PATHEXT) e o comando roda pelo caminho devolvido. No Windows, `subprocess.run(["npm", ...])` falha com `FileNotFoundError`, porque o `CreateProcess` só tenta `.exe` e não acha o `npm.cmd`. A saída é lida em UTF-8, não na página de código do console.
- Ferramenta ausente: a etapa fica `skipped` (`npm not found`, `git not found`), sem erro. Uma ferramenta que não inicia ou estoura o tempo (`tool_failed_to_start`, `tool_timeout`, com o comando em `details`) faz a etapa ficar `failed`, com a mensagem e o comando. As outras etapas continuam.
- O `visier install` sai com código 1 se alguma etapa terminou `failed` (depois de mostrar tudo). `skipped` não conta.
- Nenhum traceback cru: o `main()` da CLI transforma erro inesperado em `VisierError` (`unexpected_error`, código de saída 2). `--debug` mostra o traceback de verdade (nas etapas e no `main()`).
- A saída nunca quebra por causa do console: se o stdout ou o stderr não codifica `✓ → ✗` ou algum caractere do JSON, cai para `OK -> x` e para escapes Unicode do JSON.

## Perfil de hardware

Precedência, em todo o código: flag `--perfil` > `hardwareProfile` no `visier.config.json` > detecção automática (o que o `visier doctor` mediu, ou RAM e núcleos se ele ainda não rodou). `hardwareProfile` só aceita `auto`, `leve`, `padrao` ou `completo`.

- `visier doctor [--perfil X]` mostra `Profile: <x> (flag|config|auto)`. O `machine.json` guarda só o que o hardware merece, e a flag e o config são aplicados na leitura.
- O modelo de transcrição do `ingest` é: `--model`, depois `transcription.model` do config (se não for `auto`), depois o modelo do perfil em vigor.
- A estimativa (`visier estimate`) usa o mesmo perfil no portão do perfil leve.
- `visier install --perfil X` grava o perfil no config só se ele ainda for `auto` (ou não existir). Se o config já tem outra escolha, ela fica, o install avisa (`keeps hardwareProfile '<x>'; --perfil <y> was not applied`) e o modelo baixado é o do config, que é o que o `ingest` vai usar.

## Scripts de instalação

- FFmpeg só é instalado se faltar ou se não tiver libass.
- O pacote `visier` não usa mais `--force`: se não está instalado, instala; se está (uv ou pipx), roda `upgrade`, que não faz nada na versão mais recente. Instalação não gerenciada por uv ou pipx é deixada como está.

## `visier doctor`

Reaproveita os checks `project`, `claude-files`, `motion`, `gsap-skills` e `whisper-model` (`installer.doctor_checks`), todos opcionais no doctor, que pode rodar antes da instalação.
