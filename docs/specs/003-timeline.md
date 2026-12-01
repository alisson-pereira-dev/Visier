# Spec 003: Timeline

Status: planejada · próxima entrega da fase 0 · ADRs: 0003, 0009, 0002

## Objetivo

Definir o schema da `timeline.json`, o contrato central entre agentes, motor, Studio e Revisor. O schema completo (JSON Schema 2020-12) é a próxima entrega; esta spec fixa os requisitos que ele precisa cumprir.

## Requisitos do schema

1. **Versão:** campo `schemaVersion` com versionamento semântico; migrações para versões anteriores.
2. **Projeto:** formato (9:16, 1:1, 16:9), resolução, frame rate, plataforma de destino, perfil do canal, motor de animação (GSAP ou Anime.js).
3. **Tempo:** em frames com taxa explícita ou segundos racionais. Nunca float acumulado.
4. **Fontes:** referências a arquivos de `input/` e `assets/` por id do catálogo e hash, nunca por caminho absoluto.
5. **Trilhas tipadas:** vídeo principal, B-roll, motion, legenda, música, efeitos sonoros, voz.
6. **Clipes:** intervalo de origem, posição na trilha, velocidade, volume, transição de entrada e saída.
7. **Edição pela transcrição:** cada clipe de fala referencia os ids de segmento e palavra da transcrição, para que o Studio risque o texto cortado e o Revisor detecte frases interrompidas.
8. **Câmera e keyframes:** zoom, pan e crop por keyframe, com easing nomeado (linear, ease-in, ease-out, ease-in-out, cubic-bezier).
9. **Reenquadramento:** modo (fixo, rastreio de rosto, manual) e suavização.
10. **Layout:** elementos de texto e motion apontam para slots nomeados (spec 009), nunca para coordenadas.
11. **Motion:** referência ao template ou composição, parâmetros, duração e slot.
12. **Legendas:** preset, estilo de destaque e fonte dos dados (transcrição ou legenda fornecida).
13. **Áudio:** alvo de loudness, ducking entre trilhas, filtros de limpeza.
14. **Marcadores:** capítulos, apontamentos do Revisor, comentários do usuário.
15. **Proveniência:** cada elemento registra o agente que o criou e a justificativa curta.
16. **Licenças:** cada fonte externa carrega a licença do catálogo de assets.
17. **Exportação:** mapeamento documentado para OpenTimelineIO (fase 2).

## Validação

- **Sintática:** JSON Schema.
- **Semântica (motor):** intervalos dentro da duração da fonte, ausência de buracos não intencionais na trilha principal, slots existentes para o formato, assets presentes no catálogo, durações de motion iguais às da timeline, legendas dentro dos clipes.
- Erros de validação têm caminho, motivo e correção sugerida, num formato que o agente consegue usar diretamente.

## Critérios de aceite

- Exemplos válidos e inválidos em `tests/timeline/` cobrem cada requisito.
- O motor renderiza um exemplo de cada tipo de trilha.
- A conversão para OTIO de um exemplo simples abre no DaVinci Resolve (fase 2).

## Questões abertas

- Unidade de tempo canônica (frames ou segundos racionais).
- Se motion e legenda premium entram como trilhas separadas ou como tipos de clipe numa trilha de sobreposição.
