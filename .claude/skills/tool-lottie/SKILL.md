---
name: tool-lottie
description: Using Lottie animations (After Effects exports via Bodymovin) in Visier - asset requirements, how to embed them in a HyperFrames template deterministically, and licence checks. Load when a user provides a Lottie JSON or asks to bring an After Effects animation into a video.
---

# Lottie in Visier

Lottie is how After Effects animations reach Visier: a designer exports a composition with the Bodymovin plugin (MIT) as JSON, puts it in `workspace/assets/lottie/`, and a template plays it as a shape layer.

## Asset requirements

- JSON with `layers`, `w`, `h`, `fr`, `ip`, `op` (the asset scan flags files that are not Lottie).
- Prefer shape layers and text converted to shapes; images embedded in the JSON make it heavy.
- Expressions and some effects do not export; ask the designer to bake them.
- Record the licence in `assets/lottie/licenses.json`.

## Embedding deterministically

HyperFrames seeks Lottie when the player is created with `autoplay: false`, `loop` set explicitly, and the instance is pushed to `window.__hfLottie`. Use the dotLottie web player from local files (copy `dist/index.js` and the `.wasm` from one pinned release into the template's assets), never from a CDN:

```html
<canvas id="anim" style="width:100%;height:100%"></canvas>
<script type="module">
  import { DotLottie } from "./assets/dotlottie-web/index.js";
  DotLottie.setWasmUrl(new URL("./assets/dotlottie-web/dotlottie-player.wasm", import.meta.url).href);
  const p = new DotLottie({ canvas: document.getElementById("anim"), src: "assets/anim.json",
                            autoplay: false, loop: false, renderConfig: { autoResize: false } });
  window.__hfLottie = window.__hfLottie || []; window.__hfLottie.push(p);
</script>
```

List the JSON and the player files in the template's `assets` array so the engine copies them into the composition.

## Status in Visier

The starter catalogue has no Lottie template yet. Creating one is the recommended first community contribution: copy `shape-burst`, replace the SVG with the canvas above, and pass `visier template validate`.

## Sources

- HyperFrames `references/runtimes.md`, dotLottie section (Apache 2.0), commit 12afa42. Checked 2026-12-01.
- Bodymovin (airbnb/lottie-web, MIT).
