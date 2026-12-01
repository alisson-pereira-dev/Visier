# ADR 0010: Skills: adotar, adaptar ou criar

Status: proposto · Data: 01/12/2026

## Contexto

Já existem skills de vídeo da comunidade (ffmpeg-skill, skills da HyperFrames, claude-code-video-toolkit, Tella, HeyGen). Recriar o que já é bom desperdiça esforço; adotar o que é ruim compromete a qualidade.

## Decisão

Para cada skill planejada:

1. **Levantar** o que existe.
2. **Avaliar** pelos critérios da spec 015 (licença, adoção, manutenção, qualidade, encaixe).
3. **Adotar** se passar em todos; **adaptar** (fork com crédito) se passar em parte; **criar** se não existir ou não passar.
4. Ao criar, pesquisar fontes primárias: documentação oficial na versão fixada, livros de ofício, normas e comunidade, nessa ordem.
5. Toda skill termina com ficha de fontes, versão da ferramenta e data de verificação.

Formato: `SKILL.md` curto (até ~300 linhas), `references/` sob demanda, `scripts/` testados, `examples/` com entradas e saídas. Escrita em inglês.

## Consequências

- O levantamento vem antes da escrita, em todas as skills.
- Skills adotadas de terceiros são fixadas por versão e reavaliadas a cada atualização.
