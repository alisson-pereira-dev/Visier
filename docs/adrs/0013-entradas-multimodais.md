# ADR 0013: Entradas multimodais

Status: proposto · Data: 01/12/2026

## Contexto

Muitos criadores já têm legenda (exportada da plataforma ou de outro editor) ou roteiro do vídeo. Ignorar esse material desperdiça tempo de transcrição e informação sobre a intenção do vídeo.

## Decisão

- `workspace/input/` aceita vídeo (MP4, MOV, MKV, WebM), legenda (SRT, VTT, ASS) e roteiro (TXT, MD, DOCX, PDF), separados ou juntos.
- Agrupamento em job: uma subpasta por pacote, ou arquivos com o mesmo nome base (`aula3.mp4`, `aula3.srt`, `aula3.roteiro.md`). Ambiguidades são perguntadas ao usuário.
- **Legenda fornecida:** é alinhada ao áudio (forced alignment) e, se a confiança for suficiente, substitui a transcrição completa. Senão, o motor transcreve e avisa.
- **Roteiro fornecido:** vira referência do Roteirista e permite achar tomadas repetidas e escolher a melhor de cada trecho.
- **Só roteiro:** modo de pré-produção (plano de gravação, lista de B-roll a captar).
- **Só legenda:** aceita apenas para revisão ou estilização de legenda de um vídeo já presente.

## Consequências

- O ingestor ganha a etapa de alinhamento e de leitura de documentos (DOCX e PDF com bibliotecas permissivas).
- A estimativa considera o tempo economizado quando há legenda.
