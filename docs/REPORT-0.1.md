# Relatório da versão 0.1

01/12/2026. O que foi construído, como foi verificado e o que ainda não foi verificado.

## O que existe

| Parte | Conteúdo |
| --- | --- |
| Motor (`engine/visier/`) | ~5.700 linhas de Python: workspace e entradas, estimativa e portões, ingestão, transcrição, edição, timeline, layout, legendas, motion, render, QA, assets, Studio e CLI |
| CLI `visier` | 21 comandos: install, doctor, status, estimate, approve, ingest, transcript, timeline, captions, layout, sheet, render, qa, template, assets, tokens, stage, resume, clean, studio, update (cada um com saída `--json` para agentes) |
| Agentes | Produtor (sessão principal, `CLAUDE.md`) + 13 subagentes em `.claude/agents/` |
| Slash commands | 19 em português + 9 aliases em inglês |
| Skills | 18 próprias (~9.800 palavras), com fontes e data de verificação; mais as 3 skills oficiais da GSAP instaladas pelo `visier install` |
| Templates | 10, cada um com versão Anime.js e GSAP, `preview.mp4`, README e manifesto |
| Presets | 5 plataformas, 5 estilos de legenda, sistema de layout com 14 slots, perfis de ritmo, vícios de fala por idioma |
| Visier Studio | página local somente leitura: player da edição, timeline, transcrição com cortes riscados, atividade, revisão, versões e biblioteca |
| Documentação | PRD, 13 ADRs, 15 specs com notas de implementação, levantamento de skills, sistema de layout, guia de assets (EN e PT), guia rápido (PT), CONTRIBUTING |
| Instalação | `install.sh`, `install.ps1`, wheel com os dados embutidos, CI para Linux, macOS e Windows |

## Como foi verificado (neste ambiente: Linux, 2 núcleos, sem GPU, FFmpeg 6.1, Python 3.13, Node 22)

- **121 testes automatizados passando**, incluindo:
  - fluxo completo pela CLI com vídeo gerado: estimativa, ingestão, corte, legendas, música com ducking, punch-in, preview, render final, QA aprovado (loudness dentro de ±1 LU de -14 LUFS) e o Studio servindo os dados;
  - legenda fornecida aceita quando sincronizada e rejeitada quando fora de sincronia;
  - portão vermelho bloqueando a ingestão até a aprovação;
  - alertas de assets (resolução baixa, transparência falsa, overlay sem alpha, sem licença);
  - reenquadramento seguindo um rosto (amostras sintéticas);
  - composição de lower third via HyperFrames com Anime.js e com GSAP;
  - todos os 14 slots em todas as 5 plataformas dentro da área segura;
  - colisão entre legenda e lower third detectada pelo validador.
- **Ruff e mypy sem erros.**
- **Wheel instalada numa venv limpa**: `visier install` criou o projeto, instalou o runtime de motion e renderizou um template.
- **Inspeção visual**: os 10 templates (folha de contato) e o Studio (screenshot com player, legenda, lower third e timeline). Três problemas foram achados e corrigidos assim: gráfico de barras quebrado, separador de milhar em inglês e legenda colidindo com o lower third.

## Decisões tomadas durante a construção

- **Saída com transparência da HyperFrames confirmada** na prática (WebM VP9 com alpha). Resolveu a questão aberta do ADR 0002.
- **Anime.js como motor padrão.** É MIT e, neste ambiente, renderizou um lower third em ~12 s contra ~45 s da GSAP. A GSAP continua disponível e é escolhida pelo Produtor quando o projeto pede.
- **Anime.js fixado na 4.5.0** (o npm já tem a 5.0.0), porque o adaptador da HyperFrames usa a API da v4.
- **Sem GPU, o render de motion usa `--no-browser-gpu`**: a detecção automática travou a captura aqui.
- **Cenas pelo FFmpeg e rostos pelo OpenCV** (sem downloads extras), no lugar de PySceneDetect e MediaPipe. O OpenCV fica fixado abaixo da versão 5, que removeu os detectores usados.
- **"um" removido da lista de vícios em português**: um teste mostrou que cortava o artigo "um".
- **Legendas e gráficos não podem se sobrepor**: virou regra do validador, depois de aparecer no render.

## O que não foi verificado (e por quê)

| Item | Situação |
| --- | --- |
| Transcrição real com faster-whisper | O download dos modelos (Hugging Face) é bloqueado neste ambiente. O código segue a API documentada, mas só rodou com transcrição falsa nos testes. **Primeiro teste a fazer no seu PC.** |
| Windows e macOS | Só Linux foi testado. A CI está configurada para os três sistemas. |
| Agentes rodando no Claude Code | Agentes, comandos e skills estão escritos, mas uma sessão real do Claude Code coordenando subagentes não pôde ser executada aqui. |
| Detecção de rosto em pessoas reais | O código roda; os vídeos de teste não têm rostos. |
| Encoders de hardware (NVENC, QSV, AMF, VideoToolbox) | Sem GPU aqui. Há fallback automático para x264. |
| Estimativas de tempo e tokens | Coeficientes iniciais; precisam de calibração com jobs reais (o histórico em `~/.visier/history.jsonl` faz isso). |
| Nome `visier` no PyPI | Não verificado. Os scripts de instalação usam `visier[full]`, que só funciona depois da publicação; até lá, instale pelo repositório (`pip install -e .`). |

## Ainda não implementado (fases seguintes)

- Legendas premium via HyperFrames e template de Lottie.
- Medição de contraste sobre o vídeo real, frame a frame (a função WCAG existe).
- Dissolve cruzado real entre clipes (hoje: fade a partir do preto) e curvas `cubic-bezier` exatas.
- Alinhamento forçado de legendas (hoje: checagem de sobreposição com a fala) e diarização.
- Cor e LUTs, Three.js, exportação OpenTimelineIO, fila de jobs, tradução de legendas, thumbnails.
- Studio v2 (aprovar portões e comentar) e v3 (ajustes leves).
- Medição exata de tokens por subagente (hoje: registro pelo Produtor com `visier tokens`).

## Próximos passos sugeridos

1. Criar o repositório no GitHub e subir este código; conferir a CI nos três sistemas.
2. No seu PC: `pip install -e ".[dev,full]"`, `cd motion && npm ci`, `visier install` e `visier doctor`.
3. Rodar um vídeo real seu, de 2 a 5 minutos, com `/reels` no Claude Code. Isso valida a transcrição, os rostos e os agentes.
4. Ajustar presets e coeficientes com o que aparecer, e publicar no PyPI.
