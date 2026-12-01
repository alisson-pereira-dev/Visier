# Spec 004: Ingestão e análise

Status: implementada (MVP 0.1) · ADRs: 0001, 0007, 0013

## Objetivo

Transformar o material bruto em índices que os agentes leem com poucos tokens, sem gastar nenhum token nessa fase.

## Etapas

| Etapa | Ferramenta | Saída |
| --- | --- | --- |
| Probe e integridade | ffprobe | duração, codecs, fps, faixas, rotação, VFR |
| Normalização | FFmpeg | cópia em CFR quando a fonte é VFR |
| Proxy | FFmpeg | 540p ou 720p, GOP curto, para preview e Studio |
| Áudio de análise | FFmpeg | WAV mono 16 kHz |
| Transcrição | faster-whisper (int8 em CPU) com Silero VAD | palavras com tempo e confiança |
| Alinhamento de legenda | alinhamento forçado | legenda fornecida com tempo por palavra e confiança |
| Leitura de roteiro | parsers de TXT, MD, DOCX, PDF | texto do roteiro com seções |
| Cenas | PySceneDetect | cortes de câmera |
| Silêncio | Silero VAD + limiar de energia | intervalos de silêncio |
| Loudness | FFmpeg `ebur128` | integrado, faixa, pico real |
| Rostos | MediaPipe | posição de rosto por amostra, para reenquadramento e layout |
| Folhas de contato | FFmpeg + Pillow | grades de frames por trecho |
| Mapa de destaques | Analista de conteúdo (LLM) | `highlights.json` (única etapa com tokens, opcional na fase local) |

## Requisitos

1. Tudo antes do mapa de destaques roda sem rede e sem tokens.
2. Modelo de transcrição escolhido pelo perfil de hardware (leve: small; padrão: medium ou distil; completo: large-v3), sobrescrevível.
3. Detecção de idioma automática, com opção de forçar.
4. Transcrição compacta para LLM no formato `[s0123 00:12:03] texto`, com ids estáveis.
5. Vídeos longos processados em blocos com checkpoint por bloco.
6. Tudo em cache por hash da fonte e versão da ferramenta.
7. Folhas de contato só para trechos pedidos, com resolução escolhida para caber no orçamento de imagens.
8. Legenda fornecida com confiança de alinhamento abaixo do limiar gera aviso e transcrição completa.
9. Roteiro fornecido é alinhado à transcrição para marcar tomadas repetidas de cada trecho.

## Critérios de aceite

- Amostras de teste em português e inglês com transcrição comparada a uma referência (WER dentro do esperado para o modelo).
- Um vídeo de celular VFR sai com proxy sincronizado.
- Repetir a ingestão do mesmo arquivo usa o cache e termina em segundos.

## Questões abertas

- Ferramenta de alinhamento forçado com licença permissiva e boa qualidade em português (avaliar opções na pesquisa da skill `tool-faster-whisper`).
- Diarização (quem fala) no MVP ou na fase 2, por causa de licenças e peso dos modelos.

## Implementação (0.1)

Implementada em `ingest.py`. Desvios: cenas pelo filtro `scdet`/`select` do FFmpeg em vez do PySceneDetect, e rostos pelo Haar cascade do OpenCV (incluído no pacote, sem download) em vez do MediaPipe, para manter a instalação leve. Alinhamento de legenda: verificação de sobreposição com a fala detectada (forced alignment real fica para a fase 2). Diarização: fase 2. Transcrição real não testada neste ambiente (sem acesso ao Hugging Face); os testes usam transcrição falsa.
