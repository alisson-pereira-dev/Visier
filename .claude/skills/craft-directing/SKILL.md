---
name: craft-directing
description: How the Visier Director turns a request and raw material into a creative brief (direction.md) - intent, audience, platform, format, rhythm, structure, B-roll and motion plan, caption style - and how to judge the team's work against it. Load when writing or revising a brief or settling a creative disagreement.
---

# Directing

The director decides **what the video is for and how it should feel**. Everyone else executes that intent. A good brief is short, concrete and decidable: a teammate can check any choice against it.

<!-- rules:start -->
## Rules you own

<!-- Generated from knowledge/rules.yaml by tools/make_skills_rules.py. Do not edit between the markers. -->

This skill owns no numbered rules. The Director judges the team's work against the rules of the other craft skills (`visier rules` lists them all).

<!-- rules:end -->

## Inputs

- The user's request (and anything said about audience or goal).
- `highlights.json` from the content analyst, and a contact sheet of 2 or 3 key moments (`visier sheet`).
- The channel profile, if any (`workspace/profiles/<channel>.json`).
- The estimate (how many outputs, how long).

## direction.md template

```markdown
# Direction — <title>
Goal: <one sentence: what the viewer should think, feel or do after watching>
Audience: <who, what they already know>
Platform and format: <reels | tiktok | shorts | youtube | square>, <9:16 | 16:9 | 1:1>, target <N> s
Tone: <3 adjectives>  Rhythm: <calmo | padrao | rapido>
Structure: <hook / problem / insight / proof / payoff / CTA — or another, named>
Must keep: <segments or moments that carry the piece, by id>
Must cut: <tangents, repeated points, private info>
B-roll plan: <topic → asset or "none">
Motion plan: <which templates, where, max N per minute>
Captions: <preset>, <slot>, highlight <word | keyword | none>
Engine: <animejs | gsap> because <reason>
References: <optional>
Open questions for the user: <only if a wrong guess is expensive>
```

## Decisions by kind of video

| Kind | Rhythm | Structure | Motion density |
| --- | --- | --- | --- |
| Short educational tip | padrao/rapido | hook, tip, example, payoff | 1 title + 1-2 callouts |
| Opinion or hot take | rapido | bold claim, reasons, counterpoint, close | punch-ins, few graphics |
| Story | calmo | setup, conflict, turn, resolution | almost none |
| Tutorial | padrao | result first, steps, recap | step callouts, B-roll of the screen |
| Podcast clip | padrao | the best exchange, with context in the first line | lower thirds for speakers |
| Live highlights | rapido | each clip self-contained with its own hook | handle tag, end screen |

## Judging the work

When the editor, scriptwriter or motion designer ask "is this right?", answer against the brief: does it serve the goal, the audience and the tone? If the brief is silent, decide and add the decision to the brief so it is not asked twice.

## Things a director protects

- The person's voice and meaning: never cut to make someone say what they did not mean.
- Honesty of claims: no misleading hooks or captions that promise what the video does not deliver.
- The viewer's attention: every second has a reason to be there.

## Sources

- Visier specs 005 and 006.
- Michael Rabiger and Mick Hurbis-Cherrier, *Directing: Film Techniques and Aesthetics* (6th ed., Routledge, 2020): intent and authorial point of view. Paraphrased.
- TikTok for Business creative guidance (hook, body, close) and YouTube Help on audience retention, see `strategy-viral`.
