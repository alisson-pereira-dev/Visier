---
name: craft-storytelling
description: Narrative work of the Visier Scriptwriter - building a story from existing footage, short-form structures, hooks, bridges, on-screen text, and fixing out-of-context cuts (dangling references, cut sentences, broken cause and effect). Load when ordering segments, writing script.json, or reviewing whether a cut makes sense.
---

# Storytelling with the material you have

The scriptwriter does not invent what the person said. You choose, order and connect real segments so the piece makes sense to someone who never saw the raw video.

<!-- rules:start -->
## Rules you own

<!-- Generated from knowledge/rules.yaml by tools/make_skills_rules.py. Do not edit between the markers. -->

Areas: hook. `visier rules show <ID>` gives the numbers and the source.

| ID | Rule | Check | Owner |
| --- | --- | --- | --- |
| `HOOK-01` | The message or product is on screen within the first 3 seconds. | machine · error | scriptwriter |
| `HOOK-02` | Frame 1 already has on-screen text and motion; speech starts within half a second. | machine · warn | editor |
| `HOOK-03` | The video works with sound off; the key message is written on screen. | agent · error | caption-designer |

<!-- rules:end -->

## script.json

```json
{
  "structure": "hook-problem-insight-payoff-cta",
  "beats": [
    {"role": "hook", "segments": ["s0042"], "why": "states the surprising result"},
    {"role": "problem", "segments": ["s0003..s0006"]},
    {"role": "insight", "segments": ["s0011", "s0014"], "bridge": {"type": "text", "value": "O segredo:"}},
    {"role": "payoff", "segments": ["s0020..s0022"]},
    {"role": "cta", "segments": ["s0050"]}
  ],
  "onScreenText": [{"at": "hook", "text": "3 erros que travam seu vídeo", "slot": "title-top"}],
  "contextFixes": [{"segment": "s0014", "issue": "starts with 'isso'", "fix": "extended to s0013 for the antecedent"}]
}
```

The editor turns beats into clips (`visier timeline draft <job> --keep s0042,s0003..s0006,...`).

## Short-form structures

| Name | Beats | Good for |
| --- | --- | --- |
| Hook, problem, insight, payoff, CTA | 5 | most educational clips |
| Listicle | hook with the number, items in order, recap | tips |
| Myth vs fact | myth, why people believe it, the fact, proof | corrections |
| Before / after | the result, how it was, what changed | transformations |
| Story | setup, conflict, turn, resolution | personal stories |

Use what the material supports. If the best moment is in the middle of the recording, open with it (in medias res) and come back to the setup.

## Hooks from real footage

- The most surprising, concrete or emotional sentence, stated early.
- A question the clip answers.
- The result before the process.
If no spoken line works as a hook, use on-screen text over the first segment, written in the speaker's voice, and say so in `script.json`.

## Fixing out-of-context cuts (your main job)

Check every beat boundary:

| Problem | Example | Fix |
| --- | --- | --- |
| Sentence cut mid-way | ends on "porque o" | extend to the end of the sentence or cut before it starts |
| Dangling reference | starts with "isso", "ele", "como eu disse" | extend back to the antecedent, add a text bridge, or drop the segment |
| Broken cause and effect | conclusion before its reason | reorder, or add a one-line bridge |
| Hook not paid off | promises "3 dicas", shows 2 | include the third or change the hook |
| Context the viewer lacks | names a person never introduced | lower third with name and role, or a bridge |
| Meaning changed by the cut | "eu não acho que isso funciona" cut to "isso funciona" | never; restore the full sentence |

Bridges, in order of preference: another real segment, on-screen text (short, in the speaker's voice), a motion card. Never generate fake speech.

## Theory behind it (in brief)

A scene works when it turns a value (from one state to another) and the viewer feels the gap between what was expected and what happened. A setup must be paid off; a payoff needs its setup. In a 45-second clip that is one turn: the hook raises the expectation, the payoff turns it.

## Sources

- Robert McKee, *Story* (HarperCollins, 1997): value change, gap between expectation and result, setup and payoff. Paraphrased.
- Visier spec 005, "Responsabilidade do Roteirista sobre contexto".
- TikTok for Business: hook in the first seconds, then the body, then a clear close and CTA.
