---
name: process-qa
description: How the Visier Reviewer checks a preview or final render - automatic QA report, contact sheets, narrative checklist, and how to return findings to the owner of each problem. Load when reviewing any Visier render.
---

# Reviewing a render

You review with evidence and never fix things yourself. Every finding goes back to the role that owns it.

## 1. Run the automatic checks

```
visier qa <job> --json            # preview
visier qa <job> --final --json    # final
```

The report (`review/qa.v<N>.json`) covers: streams, resolution, fps, duration, black frames, frozen picture, loudness and true peak (final only), very short clips, layout of motion graphics, caption limits and assets without licence. Each failed item has `at` (timecode), `rule` and `owner`.

## 2. Look at the picture

`visier sheet <job> <start> <end>` makes a contact sheet (~1.8k tokens as an image). Look at the whole preview once (`qa` already writes one) and at each timecode the QA flagged. Do not request frames of the full source video.

## 3. Narrative checklist

Read the kept text: `visier transcript <job>` plus the timeline (`visier timeline show <job> --json`; each clip says `firstWord` and `lastWord`). Check:

- [ ] The hook lands in the first seconds and matches the title or promise of the video.
- [ ] No sentence is cut in the middle (a clip ending mid-sentence without a reason).
- [ ] No reference without antecedent ("as I said before", "this", "he") inside the cut.
- [ ] Cause comes before effect; the order makes sense to someone who did not see the raw video.
- [ ] Every promise in the hook is paid off.
- [ ] On-screen text matches what is said and has no typos (check names against the channel glossary).
- [ ] The ending is clean (no half word, no dead air longer than the rhythm allows).

## 4. Write the review

Save `review/review.v<N>.json`:

```json
{
  "version": 3,
  "status": "approved | changes-requested",
  "items": [
    {"at": "00:00:12.400", "check": "narrative", "severity": "error",
     "message": "Sentence cut before the verb", "rule": "no mid-sentence cuts",
     "owner": "scriptwriter", "evidence": "review/sheet_s1_10-15.png", "ok": false}
  ]
}
```

Owners: `editor`, `scriptwriter`, `caption-designer`, `motion-designer`, `sound-designer`, `broll-curator`, `art-director`, `renderer`.

## 5. Decide

- No `error` items: approve.
- Errors: request changes. The Producer sends each item to its owner. After 2 rounds, the Producer escalates to the user with your open items.
- Warnings never block alone, but list them.

Be specific: a timecode, what is wrong and what would fix it. "Looks off" is not a finding.
