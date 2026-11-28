---
name: aistudio-manhwa-image-gen
description: Generate consistent character sheets, recurring props, and timed flat-color webtoon artwork using the available image generator or the user's chosen AI Studio workflow.
---

# Manhwa Image Generation

Use Manhwa Recap Storyboard v3 for pacing, reference sheets and reveal rules. Read the project's series bible and reviewed beat list. Match the current user's visual references; the default is flat 2D Korean drama webtoon art with fine contours and restrained cel shadows.

Generate or ingest neutral identity and location references. Review the first character sheet and scene together. Keep identity tied to the master sheet across batches. Assign references by role, use an earlier scene frame only for deliberate continuity, and preserve the story's actual era and setting.

Generate each NEW composition using its prompt, shot layout and reference anchors. Keep editor lettering and future reveals out of the base artwork. Use clean insets and reaction strips where the spoken beat calls for them. Follow [prompt templates](references/prompt-templates.md) for missing prompts. Save each output using its agreed filename in `production/assets/panels`. Keep existing files for REUSE appearances. Use the native image generator in ChatGPT Work where available. If the user chooses AI Studio, use the available image model and identify each downloaded asset before mapping it.

Check the parsed asset queue with [check_panel_progress.py](scripts/check_panel_progress.py). For a revised storyboard check the final beat filenames directly. Inspect batches for character and prop drift, readable staging and correct counts. Deliver reference sheets and story artwork as separate assets.
