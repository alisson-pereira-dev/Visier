# Spec 014: CLI, instalação e comandos

Status: implementada (MVP 0.1) · ADRs: 0001, 0004, 0006

## Objetivo

Instalar com um comando e operar o motor pela CLI `visier`, com ou sem agente; atalhos por slash commands no Claude Code.

## Instalação

1. Pré-requisitos checados e instalados quando possível:
   - FFmpeg pelo gerenciador do sistema (winget no Windows, Homebrew no macOS, apt/dnf no Linux), nunca embutido;
   - Python 3.11+;
   - Node 22+ apenas para motion graphics.
2. Instalação do Visier: `pipx install visier` (ou `uv tool install visier`), seguido de `visier install --perfil <leve|padrao|completo>`.
3. `visier install` baixa os modelos do perfil, instala as dependências Node da pasta `motion/` e copia `.claude/` (agentes, comandos e skills) para o projeto do usuário.
4. Script de uma linha para quem não tem Python (`install.ps1` no Windows, `install.sh` no macOS e Linux) que faz os passos acima.

## Comandos

| Comando | Faz |
| --- | --- |
| `visier install` | Instala dependências, modelos e a camada de agentes |
| `visier doctor` | Checa ambiente e roda o benchmark (spec 002) |
| `visier estimate <entrada>` | Estimativa de tempo, tokens e disco |
| `visier ingest <entrada>` | Fase local |
| `visier render <timeline> [--preview \| --final]` | Render |
| `visier qa <job>` | QA automático |
| `visier studio` | Abre o Visier Studio |
| `visier assets scan \| fix` | Catálogo e correções de assets |
| `visier template list \| preview \| new \| validate` | Templates |
| `visier status [job]` / `visier resume <job>` | Andamento e retomada |
| `visier clean [--cache \| --jobs]` | Limpeza de cache e jobs antigos |
| `visier update` | Atualiza o Visier, presets e skills |

Toda saída tem modo humano (padrão) e modo `--json` para agentes.

## Slash commands

`/editar`, `/estimar`, `/reels`, `/shorts`, `/tiktok`, `/clipes N`, `/cortar-silencio`, `/legendas [estilo]`, `/zoom`, `/broll`, `/motion [tipo]`, `/template`, `/audio`, `/roteiro`, `/dirigir`, `/viral`, `/revisar`, `/exportar [plataforma]`, `/studio`.

Cada um é um arquivo em `.claude/commands/` que instrui o Produtor sobre quais etapas rodar e quais papéis acionar. Nomes em português no MVP, com aliases em inglês.

## Configuração

`visier.config.json` na raiz do projeto do usuário: limites de portões, perfil de hardware, plataforma padrão, motor de animação padrão, portões humanos, integrações opcionais. Validado por schema no início de cada comando.

## Critérios de aceite

- Instalação limpa em Windows, macOS e Linux na CI.
- `visier doctor` explica cada problema com a correção sugerida.
- Cada comando tem teste do modo `--json`.

## Questões abertas

- Nome final do pacote no PyPI (verificar disponibilidade de `visier`).

## Implementação (0.1)

Implementada em `cli.py`, `install.sh`, `install.ps1` e `.claude/commands/` (19 comandos e 9 aliases em inglês). O nome `visier` no PyPI ainda precisa ser verificado antes da publicação.
