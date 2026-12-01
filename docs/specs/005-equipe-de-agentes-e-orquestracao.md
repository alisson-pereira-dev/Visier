# Spec 005: Equipe de agentes e orquestração

Status: implementada (MVP 0.1) · ADRs: 0004, 0007

## Objetivo

Definir os 14 papéis, suas responsabilidades, entradas, saídas, modelos sugeridos e as regras de coordenação.

## Papéis

| Agente | Tipo | Responsabilidade | Lê | Escreve | Modelo |
| --- | --- | --- | --- | --- | --- |
| Produtor | Sessão principal | Estimativa, portões, delegação, orçamento, arbitragem, limite de revisões | `job.json`, resumos | `job.json` | O da sessão |
| Ingestor | Técnico | Roda a fase local | input | `media_index.json`, `transcript/` | Haiku |
| Analista de conteúdo | Técnico | Tópicos, ganchos, energia, frases citáveis, trechos ruins | transcrição compacta | `highlights.json` | Haiku (mapa) + Sonnet (síntese) |
| Diretor | Criativo | Intenção, público, formato, ritmo, plano de B-roll e motion | pedido, destaques, perfil do canal | `direction.md` | Sonnet ou Opus |
| Diretor de arte | Criativo | Brand kit, grid, tipografia, paleta, aprovação visual | direção, brand kit, catálogo de templates | `art.json` | Sonnet |
| Roteirista | Criativo | Narrativa com o material existente, gancho, pontes, textos de tela, correção de cortes fora de contexto, melhor tomada | direção, destaques, transcrição, roteiro | `script.json` | Sonnet |
| Planejador viral | Estratégico | Gancho, estrutura, duração, títulos, thumbnails, CTA, com heurísticas citadas | direção, roteiro | `strategy.md` | Sonnet |
| Editor | Técnico-criativo | Cortes, jump cuts, zooms, keyframes, reenquadramento, transições | roteiro, direção, índice | `timeline/` | Sonnet |
| Motion designer | Técnico-criativo | Templates e composições HyperFrames | direção, arte, roteiro | `motion/`, timeline | Sonnet |
| Legendador | Técnico | Legendas por preset e plataforma | transcrição, arte | legenda, timeline | Haiku |
| Sonoplasta | Técnico | Loudness, ducking, limpeza, música | índice de áudio, direção | timeline | Haiku |
| Curador de B-roll | Técnico | Casa tópicos com assets, anima imagens, checa licenças | roteiro, catálogo de assets | `broll_plan.json`, timeline | Haiku |
| Renderizador | Técnico | Validação, preview, final, versões | timeline | `output/` | Haiku |
| Revisor | Controle | QA técnico, de layout e narrativo com evidências | timeline, preview, relatórios de QA, roteiro | `review/` | Sonnet, contexto limpo |

## Regras de coordenação

1. Só o Produtor delega. Subagentes não chamam subagentes.
2. Ordem padrão: estimativa → ingestão → análise → direção e arte → roteiro → estratégia → montagem (editor, motion, legenda, áudio, B-roll) → preview → revisão → final.
3. Autoridade: o Diretor decide a intenção; o Diretor de arte, o visual; o Roteirista, a narrativa; os técnicos executam.
4. Conflitos entre papéis são arbitrados pelo Produtor com base no `direction.md`; se persistirem, o usuário decide.
5. O Revisor nunca corrige. Devolve ao dono da etapa com timecode, regra violada e evidência.
6. No máximo 2 rodadas de revisão; depois o Produtor escala ao usuário.
7. Cada subagente devolve ao Produtor um resumo de até ~200 palavras e os caminhos dos arquivos escritos.
8. Portões humanos opcionais: depois da direção, depois do roteiro, depois do preview. Configuráveis por job e no perfil do canal.

## Perfil do canal

`workspace/profiles/<canal>.json` guarda decisões aprovadas: ritmo, presets de legenda, templates, paleta, motor de animação, duração preferida, tom do roteiro. O Diretor e o Diretor de arte partem dele; mudanças aprovadas pelo usuário são gravadas de volta.

## Responsabilidade do Roteirista sobre contexto

O Roteirista detecta e corrige, antes da montagem:

- frases cortadas no meio;
- referências sem antecedente ("como eu disse antes", "isso", "ele" sem referência no trecho);
- ordem que quebra causa e efeito;
- gancho que promete algo não entregue no corte.

Correções possíveis: estender o trecho, reordenar, incluir uma ponte (outro trecho ou texto de tela) ou descartar o trecho.

## Critérios de aceite

- Cada papel tem um arquivo em `.claude/agents/` com descrição, ferramentas permitidas e modelo.
- Um job completo de teste passa por todos os papéis e produz todos os arquivos da tabela.
- Uma reprovação simulada do Revisor volta ao agente correto e respeita o limite de rodadas.

## Implementação (0.1)

Implementada em `.claude/agents/` (13 subagentes), `CLAUDE.md` (Produtor) e skill `process-job`.
