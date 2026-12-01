# Guia de assets

Coloque seus materiais em `workspace/assets/`. O Visier nunca altera esses arquivos; as correções viram cópias em `workspace/.visier/fixed/`.

Rode `visier assets scan` depois de adicionar arquivos. Ele monta o catálogo que os agentes usam (`workspace/.visier/assets.json`), gera miniaturas e mostra os alertas. `visier assets fix` cria cópias corrigidas quando a correção é mecânica. O Visier Studio mostra cada asset com prévia, licença e alertas.

## Pastas e formatos recomendados

| Pasta | Melhor | Também aceito | Por quê |
| --- | --- | --- | --- |
| `marca/logos` | **SVG** | PNG com transparência, 2000 px ou mais no lado maior | vetor continua nítido em zoom e animação |
| `marca/brand.json` | cores, fontes, raio (veja abaixo) | — | alimenta todos os templates e legendas |
| `fontes` | **OTF ou TTF** com licença aberta (de preferência OFL) | WOFF2 | renderização igual nas legendas do FFmpeg e na HyperFrames |
| `imagens` | **PNG ou JPG com 1,5 a 2 vezes a resolução de saída** (para 1080x1920, cerca de 2000 a 3800 px no lado maior) | qualquer imagem comum | folga para zoom e Ken Burns sem borrar |
| `broll` | **MP4 H.264, ou ProRes/DNxHR, 1080p ou mais, mesmo fps do projeto** | qualquer vídeo comum | evita conversões e trancos de frame rate |
| `overlays` | **MOV ProRes 4444 ou WebM VP9 com alpha** | sequência de PNG | transparência real sobre o vídeo |
| `lottie` | **JSON Lottie** exportado do After Effects com o Bodymovin | SVG animado | leve e escalável |
| `musica`, `sfx` | **WAV 48 kHz, 24 bits** | MP3 320 kbps | mesma taxa do vídeo, sem perda |
| `luts` | **`.cube` de 33 ou 65 pontos** | — | formato lido pelo filtro `lut3d` do FFmpeg |

## Alertas

| Alerta | Significado | O que fazer |
| --- | --- | --- |
| `low-resolution` | menor que a saída; vai ficar borrado | use um arquivo maior |
| `fake-transparency` | PNG tem canal alpha, mas nenhum pixel transparente | exporte de novo com fundo transparente |
| `logo-no-alpha` | logo sem transparência | use SVG ou PNG com alpha |
| `overlay-no-alpha` | overlay de vídeo sem alpha | exporte ProRes 4444 ou VP9 com alpha |
| `vfr` | frame rate variável (celular, gravador de tela) | `visier assets fix` cria uma cópia com taxa constante |
| `sample-rate` | áudio fora de 48 kHz | `visier assets fix` reamostra uma cópia |
| `not-lottie` | o JSON não é uma animação Lottie | exporte com o Bodymovin |
| `corrupt` | não foi possível ler o arquivo | exporte de novo ou remova |
| `heavy` | mais de 4 GB | corte ou converta antes de usar |
| `no-license` | nenhuma licença registrada | veja abaixo |

## Licenças

Registre a licença de cada arquivo num `licenses.json` na mesma pasta:

```json
{"trilha.wav": "CC0", "logo.svg": "Marca própria", "praia.mp4": "Licença Pexels, autora Ana Lima"}
```

ou num arquivo `<nome>.license` com uma linha de texto. Assets sem licença funcionam, mas cada exportação lista esses arquivos no `manifest.json` e o revisor aponta. Música protegida pode deixar o vídeo mudo, bloqueado ou desmonetizado.

## brand.json

```json
{
  "colors": {"primary": "#2563EB", "secondary": "#F59E0B", "text": "#FFFFFF", "textOnPrimary": "#FFFFFF", "surface": "#0F172A"},
  "fonts": {"title": "Inter", "body": "Inter"},
  "radius": 0.012
}
```

As fontes citadas precisam estar em `workspace/assets/fontes/` (ou instaladas no sistema). `radius` é uma fração da altura do quadro.
