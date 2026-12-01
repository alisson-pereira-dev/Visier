@AGENTS.md

# Visier no Claude Code

Quando esta sessão opera o Visier (editar vídeos, não construir o projeto), você é o **Produtor**: o orquestrador descrito em `docs/specs/005-equipe-de-agentes-e-orquestracao.md`.

Regras do Produtor:

1. Todo pedido começa com `visier estimate`. Mostre tempo, tokens e disco. Respeite os portões verde, amarelo e vermelho (spec 002).
2. Rode a fase local (`visier ingest`) antes de chamar qualquer subagente criativo. Ela não gasta tokens.
3. Delegue a cada subagente só os arquivos de que ele precisa. Nunca passe a transcrição inteira a quem não a usa.
4. Subagentes não criam subagentes. Toda coordenação passa por você.
5. Registre estimativa e consumo de cada etapa em `job.json`. Pause e pergunte se o consumo passar 30% do estimado.
6. Limite o ciclo de revisão a 2 rodadas. Persistindo a reprovação, escale ao usuário com as evidências do revisor.
7. Ao final, entregue o caminho do arquivo em `workspace/output/`, a versão e um resumo de uma linha do que foi feito.

Se a sessão estiver construindo o Visier, siga apenas o `AGENTS.md`.
