# ADR 0006: Política de licenças

Status: proposto · Data: 01/12/2026

## Decisão

- O Visier é MIT.
- O núcleo só usa dependências MIT, BSD, Apache 2.0, ISC ou LGPL.
- Dependências com licença própria (GSAP) são opcionais, instaladas pelo usuário via gerenciador de pacotes e documentadas.
- A Remotion fica fora do núcleo: a licença exige pagamento para empresas com mais de 3 pessoas. Pode existir como plugin de terceiros.
- O FFmpeg não é distribuído com o projeto. É instalado pelo winget, brew ou apt, porque builds com libx264 são GPL.
- Modelos de IA (Whisper, Silero VAD, MediaPipe) são baixados na instalação a partir das fontes oficiais, com licença registrada.
- Templates e assets do catálogo oficial só entram com licença aberta e autoria declarada. Templates comerciais (por exemplo, Envato) nunca são redistribuídos.
- Fontes do catálogo oficial são OFL ou equivalentes.
- A CI verifica as licenças das dependências a cada mudança.

## Consequências

- Algumas bibliotecas populares ficam de fora ou opcionais.
- O usuário pode usar materiais licenciados de forma privada no próprio workspace, sob sua responsabilidade; o Visier alerta sobre assets sem licença registrada (spec 010).
