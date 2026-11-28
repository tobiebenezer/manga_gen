---
name: manga-production-pipeline
description: Produce original narrated webtoon episodes from a premise or existing scripts. Use for scriptwriting, narration, storyboard prompts, artwork generation and FFmpeg video assembly in ChatGPT Work.
---

# Manga Production Pipeline

Use this workflow for end-to-end production or enter at the stage the user requests. Resolve all helper paths relative to this skill. Keep the user's story in a separate project directory. Use Python 3.10+, Pillow and FFmpeg/ffprobe. Project files contain the scripts, audio and artwork needed to resume a run.

1. **Write or ingest.** Follow [YouTube Script Writer](youtube-script-writer/SKILL.md). Save each part as `parts/part_NN.md`. Honor supplied scripts and preserve numbering, including gaps. Copy uploaded files to this layout; choose the intended version if duplicate numbers exist. Keep narration on its own lines and place production cues on separate lines. Use the supplied premise when no channel analysis is requested.
2. **Prepare.** Run `python3 scripts/pipeline.py prepare STORY` from the skill root. Inspect `production/production_manifest.json`, chunk texts, and the proposed panel list. Resolve spelling, continuity, ambiguous financial figures and per-section timing before synthesis. Use a root-level `series_bible.json` with the storyboard skill's active `series_style_lock` to override the default.
3. **Produce narration.** Follow [Script to Audio](aistudio-script-to-audio/SKILL.md). Keep a single approved voice per production. Example offline audition: `python3 scripts/pipeline.py audio STORY --mode local-preview --parts p01`. For finished voice files use `--mode assemble-wavs`. Honor the producer's selected voice provider. Use `--overwrite` to replace cached audio after changing text, voice or provider. Link measured audio and independently review the estimated within-chunk reveal positions by ear.
4. **Write final image prompts.** Use [Manhwa Recap Storyboard v3](manhwa-recap-storyboard-v3/SKILL.md). Review draft timings against the narration and save the edit in `production/storyboards/pNN.json`. Deliver the separate asset pack in `production/prompts/pNN.json` and the series bible. Stop here for prompt-only work.
5. **Generate images from the pack.** Follow [Manhwa Image Generation](aistudio-manhwa-image-gen/SKILL.md). Run `python3 scripts/pipeline.py image-queue STORY --parts p01` for ready jobs and missing references. Pass the stored prompt and references to the chosen image generator. Save each accepted result by its declared path. Repeat the queue after generating anchors. The CLI lists jobs; the image skill executes them.
6. **Compile and review.** Run `python3 scripts/pipeline.py render STORY --parts p01` or `--parts all --concat-final`. Follow [Video Compiler](youtube-video-compiler/SKILL.md) for the edit schema, optional music, FX and Shorts. Probe the actual output and review important reveals and the final spoken line. Deliver the requested MP4 plus relevant reusable project assets. Publish externally only on request.

For one stage, stop at the requested deliverable. For a complete production, finish feasible stages, identify missing inputs precisely, and distinguish rendered footage from plans.
