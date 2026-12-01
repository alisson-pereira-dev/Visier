# Spec 010: Assets

Status: implementada (MVP 0.1) · ADRs: 0006, 0012

## Objetivo

Permitir que os agentes usem os materiais do usuário com segurança, rapidez e poucos tokens, avisando sobre formatos ruins e licenças ausentes.

## Estrutura

```
workspace/assets/
├── marca/        logos/, brand.json
├── fontes/
├── imagens/
├── broll/
├── overlays/
├── lottie/
├── musica/
├── sfx/
└── luts/
```

## Catálogo

`visier assets scan` gera `workspace/.visier/assets.json` (e miniaturas em cache), mantendo `assets/` intocado, com: id, caminho relativo, hash, tipo, resolução, duração, fps, canal alpha, codec, taxa de áudio, tags (nome do arquivo, pasta e, opcionalmente, descrição gerada), licença e alertas. Os agentes consultam o catálogo, nunca a pasta.

## Formatos recomendados

| Pasta | Preferido | Aceito |
| --- | --- | --- |
| marca/logos | SVG | PNG com transparência, ≥ 2000 px no lado maior |
| fontes | OTF ou TTF com licença aberta (OFL) | WOFF2 |
| imagens | PNG ou JPG com 1,5 a 2× a resolução de saída | imagens comuns |
| broll | MP4 H.264 ou ProRes/DNxHR, ≥ 1080p, mesmo fps do projeto | vídeos comuns |
| overlays | MOV ProRes 4444 ou WebM VP9 com alpha | sequência PNG |
| lottie | JSON Lottie (Bodymovin) | SVG animado |
| musica, sfx | WAV 48 kHz 24 bits | MP3 320 kbps |
| luts | `.cube` 33 ou 65 pontos | — |

Esta tabela é publicada no guia de assets do GitHub, em inglês e português.

## Licenças

- Cada asset pode ter licença declarada em `licenses.json` na pasta ou em arquivo `<nome>.license`.
- Sem licença: o asset funciona, mas o export mostra aviso e lista os assets sem licença no `manifest.json` da saída.
- Integrações opcionais (Pexels, Pixabay) gravam a licença e o autor automaticamente.

## Alertas

Resolução abaixo da saída, VFR, overlay sem alpha, PNG "transparente" com fundo sólido, codec não suportado, arquivo corrompido, áudio fora de 48 kHz, fonte sem licença, asset sem licença, arquivo pesado para o perfil. Cada alerta tem severidade (info, aviso, erro) e o comando de correção.

## Correção

`visier assets fix [--all | <id>]` gera cópias corrigidas em cache, ligadas ao original por hash. O original nunca é alterado.

## brand.json

Cores (primária, secundária, neutras, fundo de texto), fontes por papel (título, corpo, legenda), escala tipográfica preferida, raio de cantos, estilo de legenda padrão, easing da marca e logo para assinatura.

## Critérios de aceite

- Cada alerta tem uma amostra de teste que o dispara.
- Um scan de 500 assets termina em menos de 1 min na máquina de referência (miniaturas incluídas, com cache).
- Nenhum teste encontra escrita em `workspace/assets/`.

## Questões abertas

- Gerar descrições automáticas de imagens e vídeos para busca (custa tokens): opcional e com estimativa, ou adiado para a fase 2.

## Implementação (0.1)

Implementada em `assets.py` e `docs/assets-guide.md` (EN e PT): catálogo em `workspace/.visier/`, miniaturas, alertas e correções em cópia.
