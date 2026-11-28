---
name: aistudio-manhwa-image-gen
description: Generate or resume webtoon images from the final prompt pack supplied by Manhwa Recap Storyboard v3. Use for character anchors, story panels and composites in ChatGPT Images or the user's chosen AI Studio environment.
---

# Generate images from a storyboard prompt pack

Read the supplied prompt pack, or the selected files in `production/prompts/pNN.json`. Manhwa Recap Storyboard v3 owns the wording, composition, layout, reveal decisions and reference assignments. If prompts are missing, route those assets to v3. A script, draft beat or raw panel cue still needs that prompt-writing stage. A prompt-only request ends when v3 delivers its pack.

Each pack contains an `assets` array. Each unique asset has `asset_id`, `output` (path relative to the production directory), `prompt` (complete generation text including the active style lock), and `references` (ordered objects with `path` relative to production and `role` such as identity, style or location). Use asset IDs and paths consistently across parts. In the timed edit each appearance points to its asset; repeated appearances, pans and editor overlays need no new image.

1. Load final prompts and referenced files. Generate missing master sheets first when another asset depends on them. If a supplied reference is unavailable, identify it and continue with independent assets.
2. Send the stored prompt verbatim and attach the specified visual references in order. Use ChatGPT's native image generation here or AI Studio when requested and available. Honor the selected batch or part. Separate reference sheets from story frames.
3. Match each returned image to the asset ID immediately. Inspect style, character identity, composition, continuity and premature reveals. Save an accepted image to its declared path. For an image in the wrong format, convert the image or correct the handoff consistently; changing a file extension alone does not convert it.
4. Reuse accepted images and resume missing jobs. Treat an existing file as a candidate for review. Retry failed renders with the same prompt. Route substantive prompt changes to v3 and preserve the revised prompt with the result.
5. Report generated, reused, failed and blocked asset IDs and file paths. Deliver requested images. Keep actual caption text, panel masks, motion and timing in the editor's manifest.
