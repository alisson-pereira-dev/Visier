"""Writes .claude/commands/*.md (slash commands). Each one instructs the Producer; aliases in English point to the same text."""

from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / ".claude" / "commands"
HEAD = "You are the Visier Producer. Load the `process-job` skill first and follow its rules (estimate and gates, local phase, delegation, token ledger, review limits).\n\n"

CMDS = {
    "editar": (
        "Edição completa com a equipe toda",
        "[pacote] [pedido]",
        "Run the full job for `$ARGUMENTS`: estimate, ingest, analysis, direction, art, script, strategy (if social), assembly, preview, review, final. Ask the user only at the gates and for real ambiguities.",
    ),
    "estimar": (
        "Só a estimativa de tempo, tokens e disco",
        "[pacote] [--outputs N --seconds S]",
        "Run `visier estimate $ARGUMENTS` and show the result as returned (gate, time, tokens, disk, alternatives). Do nothing else.",
    ),
    "reels": (
        "Corte vertical para Instagram Reels",
        "[pacote] [pedido]",
        "Full job for `$ARGUMENTS` with platform `reels` (9:16). Default caption preset `bold-highlight`, rhythm `padrao` unless the channel profile says otherwise.",
    ),
    "shorts": (
        "Corte vertical para YouTube Shorts",
        "[pacote] [pedido]",
        "Full job for `$ARGUMENTS` with platform `shorts` (9:16).",
    ),
    "tiktok": (
        "Corte vertical para TikTok",
        "[pacote] [pedido]",
        "Full job for `$ARGUMENTS` with platform `tiktok` (9:16). Respect TikTok's UI zones (the layout engine does it; do not override slots).",
    ),
    "clipes": (
        "N clipes a partir de um vídeo longo ou live",
        "[N] [pacote]",
        "Make N self-contained clips from a long recording given in `$ARGUMENTS`. Estimate with `--outputs N`. For red gates recommend `local-only` first. Use `content-analyst` clip candidates; each clip gets its own hook, its own timeline (a separate job version per clip, title `<name>-clip<k>`), and context checked by the scriptwriter.",
    ),
    "cortar-silencio": (
        "Remover silêncios, vícios e repetições",
        "[pacote] [calmo|padrao|rapido]",
        "Estimate, ingest, then `visier timeline draft <job> --rhythm <rhythm>` (default `padrao`) and render a preview. Report seconds removed. No other roles unless asked.",
    ),
    "legendas": (
        "Legendas com o estilo escolhido",
        "[job] [preset]",
        "Delegate to `caption-designer` for `$ARGUMENTS` (presets: clean, bold-highlight, karaoke, minimal, one-word). Then preview.",
    ),
    "zoom": (
        "Punch-ins e movimentos de câmera",
        "[job] [instruções]",
        "Delegate to `editor` to add camera keyframes (punch-in, ratchet, Ken Burns) following `craft-editing`. Avoid zooming every cut.",
    ),
    "broll": (
        "Plano e inserção de B-roll",
        "[job]",
        "Delegate to `broll-curator`, then `editor` to time the B-roll. Flag assets without licence.",
    ),
    "motion": (
        "Gráfico animado: título, lower third, card, contador",
        "[job] [tipo e texto]",
        "Delegate to `motion-designer` with the request in `$ARGUMENTS`. Use templates from `visier template list`.",
    ),
    "template": (
        "Criar, ver ou validar templates de motion",
        "[list|preview|new|validate] [id]",
        "Run `visier template $ARGUMENTS`. For `new`, delegate to `motion-designer` to design it, then validate and preview in 9:16 and 16:9.",
    ),
    "audio": (
        "Loudness, ducking e limpeza de áudio",
        "[job]",
        "Delegate to `sound-designer`. Then preview and report the measured loudness from `visier qa`.",
    ),
    "roteiro": (
        "Roteirista reorganiza ou corrige a narrativa",
        "[job] [instruções]",
        "Delegate to `scriptwriter`: rebuild `script.json` and fix out-of-context cuts; then `editor` applies it.",
    ),
    "dirigir": (
        "Diretor cria ou ajusta o brief",
        "[job] [intenção]",
        "Delegate to `director` to write or revise `direction.md` with `$ARGUMENTS` as guidance. Show the brief to the user.",
    ),
    "viral": (
        "Plano de gancho, estrutura, título e capa",
        "[job]",
        "Delegate to `viral-strategist`. Show `strategy.md`, keeping the official/heuristic labels.",
    ),
    "revisar": (
        "Revisão técnica e narrativa sob demanda",
        "[job]",
        "Render a preview if none exists, then delegate to `reviewer` (fresh context). Present findings grouped by owner.",
    ),
    "exportar": (
        "Render final com o preset da plataforma",
        "[job] [plataforma]",
        "If the latest version was not reviewed, run the review first. Then `visier render <job> --final` and `visier qa <job> --final`; deliver path, version and subtitles files.",
    ),
    "studio": (
        "Abrir o Visier Studio",
        "",
        "Tell the user to run `visier studio` in a terminal (it opens http://127.0.0.1:7788). It is read-only and costs no tokens.",
    ),
}
ALIASES = {
    "edit": "editar",
    "estimate": "estimar",
    "clips": "clipes",
    "cut-silence": "cortar-silencio",
    "captions": "legendas",
    "script": "roteiro",
    "direct": "dirigir",
    "review": "revisar",
    "export": "exportar",
}

OUT.mkdir(parents=True, exist_ok=True)
for name, (desc, hint, body) in CMDS.items():
    (OUT / f"{name}.md").write_text(
        f"---\ndescription: {desc}\nargument-hint: {hint}\n---\n\n{HEAD}{body}\n", encoding="utf-8"
    )
for alias, target in ALIASES.items():
    desc, hint, body = CMDS[target]
    (OUT / f"{alias}.md").write_text(
        f"---\ndescription: {desc} (alias of /{target})\nargument-hint: {hint}\n---\n\n{HEAD}{body}\n",
        encoding="utf-8",
    )
print(len(CMDS), "commands +", len(ALIASES), "aliases")
