# Contributing to Visier

Thank you for helping. Visier grows through skills, templates and engine improvements from the community.

## Before you start

1. Read `AGENTS.md` (rules for humans and agents alike) and `docs/PRD.md`.
2. Find the spec that governs what you want to change in `docs/specs/`. New behaviour in an implemented area needs a new spec; a change to a lasting decision needs a new ADR.

## Development setup

```bash
git clone https://github.com/alisson-pereira-dev/visier && cd visier
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev,full]"
cd motion && npm ci && cd ..                        # motion graphics (Node 22+)
pytest -m "not slow"                                # fast tests
pytest                                              # everything (renders real media with FFmpeg)
ruff check engine tests tools && ruff format --check engine tests tools && mypy
```

To try Visier as a user would, make a working folder outside the clone (`mkdir ~/try-visier && cd ~/try-visier && visier install`). Do not run `visier install` inside the clone: it warns you, and the `.gitignore` keeps what it creates out of the repository.

Tests generate their media with FFmpeg; no binary fixtures are committed. Tests never call an LLM or the network.

## Contributing a template

1. `visier template new my-template` and edit `index.html`, `anim.animejs.js`, `anim.gsap.js`, `template.json`.
2. No hard-coded colours or pixel positions: use the CSS variables from `motion/visier-runtime.js` and the layout box.
3. Deterministic code only: no `Math.random()`, clocks, timers or infinite repeats.
4. `visier template validate my-template` must pass; render `preview.mp4` with `python tools/make_previews.py my-template`.
5. Licence: MIT or another permissive licence, and only your own work. Templates bought on marketplaces cannot be contributed.

## Contributing a skill

Follow spec 015: survey what already exists, record the decision in `docs/skills/survey.md`, research primary sources, write `SKILL.md` (under ~300 lines) in English, cite sources with the version and the date you checked, and paraphrase books instead of copying them.

## Pull requests

- Small and focused, with tests (TDD is required for engine behaviour).
- Update the docs that describe the behaviour you changed.
- CI runs on Linux, macOS and Windows.

By contributing you agree that your contribution is licensed under the MIT licence and you follow the Code of Conduct.
