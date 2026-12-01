# ADR 0004: Claude Code primeiro, com o Produtor como sessão principal

Status: proposto · Data: 01/12/2026

## Contexto

O Visier depende de skills, subagentes e slash commands. O Claude Code oferece os três (`.claude/skills`, `.claude/agents`, `.claude/commands`), mas subagentes não podem criar outros subagentes.

## Decisão

- O Claude Code é o agente principal do MVP.
- O orquestrador (Produtor) é a sessão principal, configurada por `CLAUDE.md` e `AGENTS.md`. Os demais 13 papéis são subagentes, em um único nível.
- Cada subagente tem um modelo sugerido por função (mais barato para quem só roda scripts), registrado no seu arquivo em `.claude/agents/`.
- Toda capacidade do motor é exposta pela CLI `visier`, para que outros agentes possam operá-lo depois sem mudanças no motor.
- Compatibilidade com Codex, Cursor e Gemini CLI vem na fase 3, como camada adaptadora sobre o padrão aberto `SKILL.md` e `AGENTS.md`.

## Consequências

- O Produtor concentra a coordenação, o orçamento e os portões, e precisa de regras claras no `CLAUDE.md`.
- O contexto da sessão principal precisa ser economizado: subagentes devolvem resumos e caminhos de arquivo, não conteúdo integral.
