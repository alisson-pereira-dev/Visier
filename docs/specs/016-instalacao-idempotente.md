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
| `claude-files` | cada arquivo de `agents/`, `commands/` e `skills/` empacotado existe no projeto | sim |
| `gsap-skills` | `.claude/skills/gsap-core`, `gsap-timeline` e `gsap-performance` existem | não |
| `motion` | `hyperframes`, `animejs` e `gsap` em `motion/node_modules` com a versão do `package-lock.json` | não |
| `whisper-model` | modelo do perfil no cache do Hugging Face (`local_files_only`), sem baixar | não |

Sem Node.js 22+ a etapa `motion` fica `skipped`: a edição continua funcionando.

## Arquivos editados pelo usuário

Um arquivo de `.claude/` com sha256 diferente do empacotado é do usuário: nunca é sobrescrito, nem com `--force`, e aparece como `kept (edited by you): <arquivo>`. Só se copia o que falta. Para receber a versão nova de um arquivo editado, apague-o e rode `visier install`.

Limite conhecido: sem registro das versões já instaladas, um arquivo que o usuário não editou mas que mudou no pacote (depois de um upgrade) também conta como diferente e fica como está.

## Flags

- `--check`: só relata. Não escreve nada, não roda `npm`, `git` nem baixa modelo. Sai com código 1 se faltar uma etapa obrigatória.
- `--force`: refaz todas as etapas (`npm ci`, clone das skills da GSAP, download do modelo, cópia do que falta).
- `--json`: o relatório é `{check, force, ok, steps: [{name, required, status, detail, fix, items}], next}`.

## Scripts de instalação

- FFmpeg só é instalado se faltar ou se não tiver libass.
- O pacote `visier` não usa mais `--force`: se não está instalado, instala; se está (uv ou pipx), roda `upgrade`, que não faz nada na versão mais recente. Instalação não gerenciada por uv ou pipx é deixada como está.

## `visier doctor`

Reaproveita os checks `project`, `claude-files`, `motion`, `gsap-skills` e `whisper-model` (`installer.doctor_checks`), todos opcionais no doctor, que pode rodar antes da instalação.
