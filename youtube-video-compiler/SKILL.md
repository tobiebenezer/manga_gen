---
name: youtube-video-compiler
description: Assemble narration, reviewed storyboard cuts, webtoon art, timed text, music and effects into a local MP4 with FFmpeg.
---

# YouTube Video Compiler

Use the pipeline runner from the checkout root. Run prepare and audio first. Inspect `production/audio_timings.json` and listen to the narration. For optional music and sound effects, put appropriately licensed files under `production/assets/{bgm,ambience,sfx}` with the slugs in the production manifest. The mixer uses existing tracks and creates basic procedural ambience and cues when absent.

## Reviewed edit format

Copy the relevant draft from `production/storyboard_drafts` to `production/storyboards` only after editing. Files are named by part, e.g. `p01.json`. Each has a `beats` array. Merge batch manifests in timeline order. Supply integer part-relative milliseconds with contiguous coverage from zero through the measured part duration. Use the same source filename for repeated appearances. A standalone cut can look like:

```json
{"beats":[{"beat_id":"p01_b01","start_ms":0,"end_ms":3000,"image_filename":"P01_A001.png","overlay_cues":[{"text":"Four envelopes","label":"Gift table","in_ms":1400,"out_ms":3000}],"panel_cues":[{"rect":[0,0.7,1,0.3],"in_ms":1400,"out_ms":3000}]}]}
```

A panel rectangle uses fractions of the output canvas in x, y, width, height order. The compiler masks it outside the specified interval. For ordered text reveals keep earlier values visible by extending their out time. Keep overlapping text in one logical group. Put stable filenames under `production/assets/panels`. For exact reviewed reveals use still images. Render complex camera moves or animated panel compositions to an asset before compilation. Arbitrary v3 motion descriptions are editorial instructions.

Run `python3 scripts/pipeline.py render STORY --parts p01`. Without a reviewed edit the runner uses estimated segment timings and script overlays. The Work runner uses full-width landscape panels. The direct compile_video.py CLI retains its framed presentation for older workflows. Optional hero clips, Shorts and concatenation are available from the compiler CLI. For a Short use a deliberately composed vertical master.

Check the MP4 contains a video and audio stream, play the last line, and inspect reveal frames at phone size. Report any outstanding timing estimates. Keep publishing separate from rendering.
