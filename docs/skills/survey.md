# Skills survey

Levantamento feito em 01/12/2026, conforme a spec 015 e o ADR 0010. Cada repositório foi clonado e lido (SKILL.md, scripts, licença, data do último commit). Os números de estrelas não puderam ser confirmados pela API do GitHub neste ambiente; onde aparecem, vêm de páginas públicas consultadas na mesma data.

## Repositórios avaliados

| Repositório | Commit avaliado | Último commit | Licença | Conteúdo |
| --- | --- | --- | --- | --- |
| [kajisho5/ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill) | 3d17e37 | 2026-12-01 | MIT | 41 scripts Python (só biblioteca padrão) sobre FFmpeg, contrato JSON, testes, evals, 444 linhas de "gotchas" |
| [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | 12afa42 (CLI 0.10.6) | 2026-12-01 | Apache 2.0 | 9 skills oficiais, registro de blocos, CLI de render |
| [greensock/gsap-skills](https://github.com/greensock/gsap-skills) | aed9cfd | 2026-04-21 | MIT | 8 skills oficiais da GSAP (core, timeline, performance, plugins, utils...) |
| [louisedesadeleer/cut-video](https://github.com/louisedesadeleer/cut-video) (Tella) | a5a87a6 | 2026-07-09 | MIT | Corte agressivo de silêncio e vícios com alinhamento forçado (MFA) |
| [louisedesadeleer/add-zooms](https://github.com/louisedesadeleer/add-zooms) (Tella) | 34db910 | 2026-07-09 | MIT | Punch-zooms, "ratchet" e Ken Burns dirigidos pela transcrição |
| [louisedesadeleer/clipify](https://github.com/louisedesadeleer/clipify) (Tella) | 5f6b75e | 2026-08-24 | MIT | Clipes curtos a partir de gravações longas |
| [digitalsamba/claude-code-video-toolkit](https://github.com/digitalsamba/claude-code-video-toolkit) | 93aa0d0 | 2026-11-30 | MIT | Kit de vídeos explicativos com geração de imagem, voz e GPU em nuvem |
| [heygen-com/skills](https://github.com/heygen-com/skills) | 1bd5e4d | 2026-07-14 | MIT | Avatares e tradução de vídeo pela API paga da HeyGen |

## Decisões

| Skill do Visier | Decisão | Base | Justificativa |
| --- | --- | --- | --- |
| `tool-ffmpeg` | **Adaptar (conhecimento)** | ffmpeg-skill | É a referência mais completa encontrada: MIT, ativa, testada, com armadilhas documentadas (HDR, VFR, alpha, keyframes, áreas seguras). Mas o modelo dela é o agente rodar scripts diretamente, o que contraria o ADR 0003 (toda edição passa pela timeline). Ela não é embutida: as lições foram parafraseadas na nossa skill, com crédito, e ela pode ser usada lado a lado para operações avulsas fora de um job. |
| `tool-hyperframes` | **Adaptar** | skills oficiais da HyperFrames | O contrato de composição é a fonte de verdade e foi incorporado (com atribuição, Apache 2.0). Não adotamos as skills inteiras porque elas enviam uma nota de uso à HeyGen no início, promovem o app desktop e a conta da HeyGen, o que contraria o ADR 0012. A nossa skill desliga a telemetria (`HYPERFRAMES_NO_TELEMETRY=1`, `DO_NOT_TRACK=1`) e nunca roda `hyperframes events`. |
| `tool-gsap` | **Adotar + camada fina** | greensock/gsap-skills | Skills oficiais, MIT, mantidas pelo time da GSAP. `visier install` instala `gsap-core`, `gsap-timeline` e `gsap-performance`. A nossa `tool-gsap` cobre só o que é específico de vídeo: timeline pausada e posicionável, nada de `repeat: -1`, registro em `window.__timelines`. |
| `tool-animejs` | **Criar** | documentação oficial do Anime.js | Nenhuma skill oficial ou com adoção relevante encontrada. A versão atual no npm é a 5.0.0 (MIT). |
| `tool-faster-whisper` | **Criar** | documentação do faster-whisper + lição da Tella | Nenhuma skill dedicada. Lição incorporada da `cut-video`: timestamps de palavra do Whisper erram de 100 a 300 ms e embutem pausas na duração das palavras; cortes precisos exigem alinhamento ou margem e ajuste no áudio. |
| `craft-editing` | **Criar, com ideias adaptadas** | add-zooms e cut-video (Tella) | As skills da Tella são boas, mas presas ao macOS (VideoToolbox), escrevem FFmpeg direto e são calibradas para um único estilo. Adaptamos o vocabulário de movimentos (punch, ratchet, Ken Burns) e os perfis de ritmo, como regras do motor e da timeline. |
| `craft-captions`, `craft-layout`, `craft-directing`, `craft-storytelling`, `craft-motion-design`, `craft-sound-design` | **Criar** | livros, normas e guias citados em cada skill | Nenhuma skill de ofício com profundidade e fontes encontrada. |
| `strategy-viral`, `strategy-platforms` | **Criar** | documentação das plataformas | Sem candidatas com fontes; as encontradas eram listas de dicas sem referência. |
| `process-*` | **Criar** | specs do Visier | Específicas do projeto. |

## Rejeitados

- **claude-code-video-toolkit:** depende de geração paga em nuvem (imagens, voz, GPU) e da Remotion para templates. Fora do princípio "gratuito e local".
- **heygen-com/skills:** exige conta e API paga da HeyGen.

## Verificações práticas feitas neste levantamento

- **HyperFrames exporta com canal alpha.** Uma composição de 2 s em 1080×1920 foi renderizada com `hyperframes render --format webm --no-browser-gpu -q draft` e saiu em VP9 com `ALPHA_MODE=1`. Compondo sobre outro vídeo no FFmpeg (decodificando com `libvpx-vp9`), o fundo ficou transparente e o card opaco. Isso resolve a questão aberta do ADR 0002.
- **Máquinas sem GPU:** a detecção automática de GPU do Chrome travou a captura neste ambiente (llvmpipe). Com `--no-browser-gpu`, 60 frames em 1080×1920 levaram cerca de 8 s em 2 núcleos. O motor passa a usar `--no-browser-gpu` quando o `visier doctor` não encontra GPU.
- **Pacote npm:** o pacote `hyperframes` publicado está na 0.10.4, enquanto o repositório já está na 0.10.6. O Visier fixa a versão publicada.
- **Modelos do Whisper:** não puderam ser baixados neste ambiente (o Hugging Face está bloqueado pela rede). A transcrição real não foi testada aqui; os testes usam um transcritor falso.

- **OpenCV 5 removeu os Haar cascades.** O `opencv-python-headless` 5.1 não tem `CascadeClassifier`; a detecção de rosto do Visier fixa `opencv-python-headless<5` e avisa quando encontra uma versão sem cascades. Migrar para o detector YuNet (`FaceDetectorYN`, modelo MIT do opencv_zoo) é o caminho para a fase 2.

## Próxima revisão

A cada versão maior de HyperFrames, GSAP, Anime.js ou faster-whisper, ou a cada 3 meses.
