# ADR 0011: Visier Studio como visualizador web local

Status: proposto · Data: 01/12/2026

## Decisão

- O Visier Studio é uma página estática servida por um servidor Python mínimo, aberta com `visier studio`.
- Ele só lê os arquivos do workspace e é notificado por Server-Sent Events quando eles mudam.
- Não renderiza vídeo: o player toca o proxy aplicando a timeline (pulando cortes, simulando zooms, sobrepondo legendas e motion) no navegador.
- Proxies têm keyframes frequentes para saltos suaves.
- Bibliotecas de front-end só com licença permissiva (por exemplo, wavesurfer.js, BSD-3). Sem framework pesado no v1.
- Evolução em fases: v1 somente leitura; v2 portões e comentários; v3 ajustes leves validados pela timeline.
- O Studio é opcional: a CLI funciona sem ele.

## Consequências

- Acompanhar um job custa praticamente zero de CPU e nenhum token.
- A prévia no navegador é aproximada; o render final é a referência, e o Studio indica isso.
