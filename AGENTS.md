# AGENTS.md

Instruções base para qualquer agente de IA que trabalhe neste repositório, seja construindo o Visier ou operando-o.

## Produto

Visier é um kit open source (MIT) que transforma um agente de código numa equipe de edição de vídeo. O Claude Code é o agente principal no MVP; Codex, Cursor e Gemini CLI vêm depois. O motor é um pacote Python sobre FFmpeg. Motion graphics são renderizados pela HyperFrames (Node 22+), com GSAP ou Anime.js. Os agentes planejam, o motor executa e o revisor confere.

## Ordem de leitura

Antes de qualquer mudança relevante, leia nesta ordem:

1. `docs/PRD.md`
2. A spec que governa o comportamento em questão (`docs/specs/`).
3. Os ADRs citados pela spec (`docs/adrs/`).
4. Os testes da área afetada.
5. O código existente.

## Governança de specs

- Specs com status `implementada` só recebem correções de typo, links ou correções históricas aprovadas.
- Requisito novo de uma área com spec em implementação: entra nessa spec.
- Requisito novo de uma área já implementada: nova spec numerada, referenciada no PRD.
- Mudança de decisão duradoura ou contradição com ADR aceito: novo ADR, que substitui o anterior explicitamente.

## Contratos invioláveis

- Agentes nunca escrevem comandos FFmpeg crus. Toda edição passa pela `timeline.json`, validada por schema, e é executada pelo motor (ADR 0003).
- Agentes nunca escrevem coordenadas de texto ou gráficos. Escolhem slots do sistema de layout; o motor calcula os pixels (ADR 0009).
- O LLM nunca recebe o vídeo. Recebe transcrição compacta, índices e folhas de contato (ADR 0007).
- Nenhum job acima do nível verde começa sem estimativa de tempo, tokens e disco aprovada pelo usuário (ADR 0008).
- Arquivos em `workspace/input/` e `workspace/assets/` são somente leitura. Agentes escrevem só em `workspace/jobs/` e `workspace/output/` (ADR 0012).
- O núcleo usa apenas dependências MIT, BSD, Apache ou LGPL. GSAP e Remotion ficam isoladas e opcionais (ADR 0006).
- Nenhum dado sai da máquina, salvo integrações opcionais ativadas pelo usuário (Pexels, Pixabay).

## Arquitetura

Preserve estes limites:

- `engine/` (Python): ingestão, análise, timeline, layout, render, estimativa, QA. Não conhece agentes.
- `motion/` e `templates/` (HyperFrames): só composições animadas. Não leem arquivos do job diretamente; recebem parâmetros.
- `.claude/agents`, `.claude/commands`, `.claude/skills`: camada de agentes. Chamam a CLI `visier`, nunca bibliotecas internas.
- A CLI `visier` é a fronteira pública do motor e funciona sem nenhum agente.

## TDD obrigatório

Para qualquer mudança de comportamento no motor:

1. Defina o comportamento observável.
2. Escreva um teste que falhe (preferencialmente com amostra curta em `tests/samples/` e golden file).
3. Rode e confirme a falha.
4. Implemente o mínimo para passar.
5. Refatore com os testes verdes.
6. Rode os quality gates.

Testes automatizados nunca chamam LLMs nem serviços externos. Use fakes.

## Comandos de desenvolvimento

```bash
pip install -e ".[dev,full]" && (cd motion && npm ci)
pytest -m "not slow"          # rápidos
pytest                        # tudo, com render real
ruff check engine tests tools && ruff format --check engine tests tools && mypy
python tools/make_templates.py   # regenera templates a partir do gerador
python tools/make_agents.py      # regenera .claude/agents (regras comuns num só lugar)
python tools/make_commands.py    # regenera .claude/commands
python tools/make_skills_rules.py  # regenera a seção "Rules you own" das skills craft-* e dos agentes (de knowledge/rules.yaml)
python tools/make_previews.py    # renderiza templates/*/preview.mp4
```

Templates, agentes e comandos são gerados: edite o gerador em `tools/` e rode-o, não o arquivo gerado.

## Quality gates

Antes de concluir uma tarefa, rode ou explique por que não rodou: testes alvo, suíte relevante, typecheck (mypy), lint e formatação (ruff), validação de schemas e de links da documentação. Informe checks executados, não executados e risco residual.

## Skills

- Skills ficam em `.claude/skills/<prefixo>-<nome>/SKILL.md`, com prefixos `tool-`, `craft-`, `strategy-` e `process-`.
- São escritas em inglês. A documentação do projeto tem versão em português.
- Toda skill nasce do processo da spec 015: levantamento do que existe, critérios de adoção, pesquisa em fontes primárias, destilação, validação e ficha de fontes.
- Livros e textos protegidos são parafraseados em regras práticas, nunca copiados.

## Estilo de trabalho

- Mudanças pequenas e focadas no módulo dono do comportamento.
- Atualize a documentação junto com o código quando o comportamento documentado mudar.
- Não refatore áreas não relacionadas nem remova trabalho existente sem pedido explícito.
- Nomes explícitos e orientados ao domínio. Comentários só para decisões não óbvias.
