# Spec 015: Skills: levantamento, pesquisa e governança

Status: implementada (MVP 0.1) · ADRs: 0010, 0006

## Objetivo

Construir o melhor conjunto de skills possível para cada ferramenta e ofício do Visier, reaproveitando o que a comunidade já validou e pesquisando a fundo o que falta.

## Catálogo planejado

| Prioridade | Skill | Camada | Usada por |
| --- | --- | --- | --- |
| 1 | `tool-ffmpeg` | Ferramenta | Editor, Renderizador, Sonoplasta |
| 1 | `tool-faster-whisper` | Ferramenta | Ingestor |
| 1 | `process-timeline` | Processo | Todos que escrevem a timeline |
| 1 | `craft-editing` (montagem e ritmo) | Ofício | Editor, Roteirista |
| 1 | `craft-captions` | Ofício | Legendador |
| 1 | `craft-layout` | Ofício | Diretor de arte, Motion, Legendador |
| 1 | `tool-hyperframes` | Ferramenta | Motion designer |
| 2 | `tool-gsap`, `tool-animejs`, `tool-lottie` | Ferramenta | Motion designer |
| 2 | `craft-directing` | Ofício | Diretor |
| 2 | `craft-storytelling` (roteiro e narrativa) | Ofício | Roteirista |
| 2 | `craft-motion-design` | Ofício | Motion designer, Diretor de arte |
| 2 | `craft-sound-design` | Ofício | Sonoplasta |
| 2 | `strategy-viral`, `strategy-platforms` | Estratégia | Planejador viral, Diretor |
| 2 | `tool-pyscenedetect`, `tool-mediapipe` | Ferramenta | Ingestor, Editor |
| 2 | `process-estimate`, `process-qa`, `process-job` | Processo | Produtor, Revisor |
| 3 | `craft-color`, `tool-threejs` | Ofício e ferramenta | Fase 2 |

## Processo por skill

1. **Levantamento:** buscar skills existentes (repositórios, marketplaces de skills, skills oficiais das ferramentas). Candidatas conhecidas: ffmpeg-skill (MIT), skills abertas da HyperFrames (Apache 2.0), claude-code-video-toolkit, skills de vídeo da Tella, skill video-edit da HeyGen.
2. **Avaliação** pelos critérios:

| Critério | Exigência mínima (a calibrar) |
| --- | --- |
| Licença | MIT, BSD ou Apache |
| Adoção | Alta para a categoria (estrelas, instalações, usuários reais em issues) |
| Manutenção | Commit nos últimos 3 meses e issues respondidas |
| Qualidade | Scripts testados, versão da ferramenta declarada, sem comandos destrutivos |
| Encaixe | Compatível com a timeline e o modelo de custo do Visier |

3. **Decisão:** adotar, adaptar (fork com crédito) ou criar, registrada em `docs/skills/survey.md` com a justificativa.
4. **Pesquisa** (ao adaptar ou criar), nesta ordem: documentação oficial na versão fixada e código-fonte; livros e normas; comunidade (issues, fóruns, receitas com prova).
5. **Destilação:** regras práticas parafraseadas, nunca trechos copiados de livros.
6. **Formato:** `SKILL.md` (até ~300 linhas), `references/`, `scripts/`, `examples/`.
7. **Validação:** cada receita com teste em amostra curta e golden file.
8. **Ficha de fontes:** fontes, versão da ferramenta e data de verificação no fim do `SKILL.md`.

## Fontes de ofício a pesquisar

- Montagem: *In the Blink of an Eye* (Walter Murch), *Grammar of the Edit* (Thompson e Bowen), *The Technique of Film and Video Editing* (Dancyger).
- Narrativa: *Story* (Robert McKee).
- Animação e motion: *The Animator's Survival Kit* (Richard Williams), *The Illusion of Life* (Thomas e Johnston).
- Layout: sistemas de grid editorial (Josef Müller-Brockmann), WCAG para contraste e fotossensibilidade.
- Áudio: EBU R128, ITU-R BS.1770.
- Legendas: guias de estilo da Netflix e da BBC.
- Plataformas: documentação oficial de TikTok, Instagram Reels, YouTube Shorts e YouTube.

## Governança

- Skills com versão própria e changelog.
- Revisão obrigatória quando a ferramenta-alvo muda de versão maior.
- Skills adotadas de terceiros fixadas por commit e reavaliadas a cada atualização.
- Contribuições da comunidade passam pelo mesmo processo e checklist.

## Critérios de aceite

- `docs/skills/survey.md` com decisão justificada para cada skill de prioridade 1 antes de escrevê-las.
- Cada skill de prioridade 1 com pelo menos um teste de receita passando.
- Nenhuma skill sem ficha de fontes.

## Implementação (0.1)

Levantamento feito em `docs/skills/survey.md`; 18 skills escritas em `.claude/skills/`. Substituídas por funções do motor: `tool-pyscenedetect` e `tool-mediapipe`.
