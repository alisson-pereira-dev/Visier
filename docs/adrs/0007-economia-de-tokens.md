# ADR 0007: Economia de tokens: o LLM não assiste ao vídeo

Status: proposto · Data: 01/12/2026

## Contexto

O custo de um job depende do texto e das imagens que entram no contexto dos modelos. Uma live de 8 horas tem cerca de 100k a 145k tokens só de transcrição em português.

## Decisão

1. O LLM nunca recebe o vídeo. Recebe transcrição compacta, índices do motor e folhas de contato dos trechos candidatos.
2. Formato compacto de transcrição para LLM: `[s0123 00:12:03] texto`. Timestamps por palavra ficam em disco, para os scripts.
3. Vídeos longos usam map-reduce: blocos de ~10 min resumidos por um modelo barato; um modelo melhor monta o mapa; só os candidatos são lidos na íntegra.
4. Modelo por função: agentes que só rodam scripts usam o modelo mais barato.
5. Cache por hash do arquivo: nada é recalculado sem necessidade.
6. Skills em camadas: `SKILL.md` curto; `references/` lido sob demanda.
7. Subagentes devolvem resumos e caminhos de arquivo ao Produtor, não conteúdo integral.
8. Perfil do canal evita refazer decisões já aprovadas.

## Consequências

- O motor precisa gerar boas representações textuais e visuais (índices, folhas de contato), o que é parte do escopo da spec 004.
- A qualidade criativa depende da qualidade desses índices.
