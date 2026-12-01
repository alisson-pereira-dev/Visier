# Spec 006: Corte, montagem e reenquadramento

Status: implementada (MVP 0.1) · ADRs: 0003, 0009

## Objetivo

Definir as operações de edição do footage que o Editor expressa na timeline e o motor executa.

## Operações

| Operação | Descrição | Base |
| --- | --- | --- |
| Remoção de silêncio | Corta intervalos acima de um limiar, com margens antes e depois da fala | índice de silêncio, auto-editor como referência |
| Jump cut | Corte dentro do mesmo plano, com punch-in opcional para disfarçar | timeline |
| Vícios de fala | Remove "é…", "tipo", "né" e repetições, por lista por idioma | transcrição palavra a palavra |
| Edição pela transcrição | Apagar trechos do texto equivale a cortar o vídeo | ids de palavra |
| Melhor tomada | Com roteiro, agrupa tomadas do mesmo trecho e escolhe por fluência, energia e ausência de erro | alinhamento roteiro-fala |
| Seleção de destaques | Extrai clipes curtos a partir do mapa de destaques | `highlights.json` |
| Reenquadramento | 16:9 para 9:16 ou 1:1 com rastreio de rosto suavizado, ou crop fixo | índice de rostos |
| Keyframes de câmera | Zoom, pan e crop com easing nomeado | timeline |
| Punch-in | Zoom rápido de ênfase em palavras-chave | timeline |
| Transições | Corte seco (padrão), fusão, transições de template | timeline |
| B-roll e PiP | Sobreposição em tela cheia, picture-in-picture, tela dividida | trilhas de B-roll |
| Imagem animada | Ken Burns e parallax 2.5D a partir de imagens | assets |

## Requisitos

1. Cortes nunca caem no meio de uma palavra: são ajustados para os limites de palavra mais próximos e para cruzamento por zero no áudio.
2. Cada corte aplica um micro-crossfade de áudio para evitar estalos.
3. Margens de fala padrão configuráveis por perfil de ritmo (por exemplo, rápido, padrão, calmo).
4. Rastreio de rosto suavizado para evitar tremor; fallback para crop central quando não há rosto.
5. Com mais de um rosto, o modo segue quem está falando quando houver diarização; senão, enquadra ambos ou pergunta.
6. Zoom digital limitado pela resolução da fonte para não pixelar (o motor avisa quando o pedido excede o limite).
7. Toda operação é declarada na timeline e renderizada pelo motor; nenhuma é aplicada destrutivamente na fonte.

## Critérios de aceite

- Amostra com silêncios longos sai com o ritmo do perfil e sem estalos audíveis.
- Amostra 16:9 com um apresentador vira 9:16 sem cortar o rosto em nenhum frame.
- Amostra com três tomadas da mesma frase e roteiro mantém só uma, a esperada pelo teste.

## Questões abertas

- Usar o auto-editor como dependência ou reimplementar a lógica de silêncio no motor (avaliação na spec 015).
- Diarização no MVP ou na fase 2.

## Implementação (0.1)

Implementada em `edit.py` e `render.py`: silêncio por perfil de ritmo, vícios e repetições, edição por ids da transcrição, melhor tomada, cortes ajustados a palavras, reenquadramento por rosto suavizado, keyframes de câmera com easing, B-roll e PiP. Cortes em cruzamento por zero foram substituídos por micro-crossfade em cada corte.
