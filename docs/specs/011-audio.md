# Spec 011: Áudio

Status: implementada (MVP 0.1) · ADRs: 0001

## Objetivo

Áudio limpo, com volume correto para cada plataforma e música que não briga com a fala.

## Requisitos

1. **Loudness por plataforma:** alvos em `presets/platforms/`, medidos e aplicados com `loudnorm` em duas passagens. Valores com fonte e data de verificação.
2. **Pico real** limitado (true peak) para evitar distorção após a compressão das plataformas.
3. **Ducking:** música abaixa automaticamente sob a fala (`sidechaincompress` ou automação de volume a partir do VAD), com ataque e liberação configuráveis.
4. **Limpeza:** redução de ruído (`afftdn` ou `arnndn` com modelo de licença compatível), filtro passa-alta, de-esser opcional.
5. **Cortes sem estalo:** micro-crossfade em cada corte e cortes em cruzamento por zero (spec 006).
6. **Música:** da pasta de assets, com corte no tempo da música quando possível (detecção de batida opcional) e fade de saída.
7. **Efeitos sonoros:** whoosh e pops sincronizados com transições e motion, a partir de `assets/sfx`.
8. **Licença:** música sem licença gera aviso forte antes do export (risco de remoção ou desmonetização).

## Critérios de aceite

- Saídas medidas com `ebur128` ficam dentro de ±1 LU do alvo da plataforma.
- Música sob fala fica abaixo do limiar configurado durante toda a fala.
- Amostra ruidosa melhora a relação sinal-ruído sem artefatos audíveis (verificação manual registrada).

## Questões abertas

- Alvos de loudness por plataforma: pesquisar documentação oficial; muitos valores circulam só em fontes não oficiais.

## Implementação (0.1)

Implementada em `render.py`: loudness em duas passagens, true peak, passa-altas, redução de ruído, ducking por sidechain, fades e micro-crossfade nos cortes.
