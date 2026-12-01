# Spec 012: Render, exportação e QA

Status: implementada (MVP 0.1) · ADRs: 0002, 0003, 0009

## Objetivo

Transformar a timeline em vídeo com uma única codificação final, o mais rápido que a máquina permite, e verificar o resultado antes da entrega.

## Render

1. **Validação** da timeline (spec 003) antes de qualquer processamento.
2. **Planejador de filtergraph:** converte a timeline num grafo FFmpeg único sempre que possível; divide em segmentos só quando o grafo fica grande demais para a memória do perfil.
3. **Camadas de motion:** renderizadas antes pela HyperFrames, em paralelo quando a máquina permite, com cache por hash dos parâmetros.
4. **Preview:** a partir do proxy, resolução reduzida, encoder mais rápido disponível.
5. **Final:** a partir das fontes originais, encoder escolhido pelo perfil:
   - hardware quando disponível (NVENC, QSV, AMF, VideoToolbox), com qualidade verificada;
   - software x264 com preset `veryfast` por padrão; preset mais lento só quando o usuário pede melhor qualidade.
6. **Presets de plataforma** em `presets/platforms/`: formato, resolução, fps, bitrate ou CRF, loudness, duração máxima.
7. **Versões:** cada render final gera `v<n>`, com a timeline usada e a diferença para a versão anterior.
8. **Manifesto:** `manifest.json` com versão da timeline, presets, encoder, duração, assets e licenças.
9. **Extras:** SRT/VTT, capítulos (para YouTube) e frame sugerido para thumbnail.

## QA automático

| Checagem | Como |
| --- | --- |
| Integridade | ffprobe da saída: duração, fps, resolução, faixas |
| Sincronia | deslocamento entre áudio e vídeo dentro da tolerância |
| Frames pretos e congelados | filtros `blackdetect` e `freezedetect` |
| Loudness | `ebur128` contra o alvo |
| Cortes | nenhum corte no meio de palavra; nenhum clipe menor que o mínimo |
| Layout | validador da spec 009 |
| Legendas | limites do preset (spec 007) |
| Licenças | lista de assets sem licença |

O Revisor recebe o relatório automático, folhas de contato dos pontos marcados e o roteiro, e adiciona a revisão narrativa. O resultado é `review.v<n>.json` com status (aprovado, reprovado), itens com timecode, regra, evidência e agente responsável.

## Critérios de aceite

- A mesma timeline renderizada duas vezes produz arquivos com o mesmo conteúdo decodificado.
- Um render final de 60 s em 9:16 com legenda e um template termina na máquina de referência dentro da meta do PRD.
- Cada checagem do QA tem uma amostra que a faz falhar.

## Questões abertas

- Tolerâncias de qualidade dos encoders de hardware (alguns produzem resultado pior em bitrate baixo); definir por benchmark.

## Implementação (0.1)

Implementada em `render.py` e `qa.py`: render de preview no proxy e final, encoder de hardware com fallback para x264, versões, manifesto, SRT/VTT, capítulos e QA com evidências.
