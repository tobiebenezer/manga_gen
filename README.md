# Manga production pipeline

Turn an original story or existing part scripts into narration, timed flat-color webtoon panels and a compiled video. The [pipeline skill](SKILL.md) coordinates the four stage skills and the user's Manhwa Recap Storyboard v3 references.

## Local run

Use Python 3.10+, Pillow, FFmpeg and ffprobe. Put the story outside this checkout with its Markdown parts in `parts/part_01.md`, `parts/part_02.md`, etc. Run these commands from the repository root:

```sh
python3 scripts/pipeline.py prepare /path/to/story
python3 scripts/pipeline.py audio /path/to/story --mode local-preview --parts p01
```

The local voice uses FFmpeg's flite filter. Use `--mode assemble-wavs --overwrite` to replace the audition with voice recordings, or select an available [online speech backend](aistudio-script-to-audio/SKILL.md).

Review the generated edit and beat timings against the voice-over. Write the final prompts with [Manhwa Recap Storyboard v3](manhwa-recap-storyboard-v3/SKILL.md) and save them under `production/prompts/pNN.json`. Inspect unique pending jobs with `python3 scripts/pipeline.py image-queue /path/to/story --parts p01`. Generate those prompts verbatim using the [image skill](aistudio-manhwa-image-gen/SKILL.md) and save their exact filenames under `production/assets/panels/`. Put the reviewed per-part JSON in `production/storyboards/`. The [compiler guide](youtube-video-compiler/SKILL.md) describes timed text and masked panels.

```sh
python3 scripts/pipeline.py render /path/to/story --parts p01
python3 scripts/pipeline.py render /path/to/story --parts all --concat-final
```

Per-part MP4s are written to `production/rendered/`. Story writing, art generation and listening review are agent-assisted stages. The local runner handles assembly, narration, edit drafts and rendering. Standalone stage scripts also support legacy framed videos and vertical teasers.
