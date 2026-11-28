---
name: youtube-video-compiler
description: >-
  Master 6-stage $0 YouTube saga video compiler for `youtube-script-writer`
  projects. Orchestrates storyboard parsing (`--max-panel-words 32`),
  `aistudio-script-to-audio` (`/browser` AI Studio `gemini-3.8-flash-tts`,
  Enzo, Narration, Temp 0.85), YouTube Studio Audio Library (`NO_COST` BGM,
  ambience, SFX), `aistudio-manhwa-image-gen` (`/browser` AI Studio
  `gemini-nano-banana-2.1` with diegetic cyan holographic status screens and
  dense room-flow panels), optional `gemini-omni-1.2-flash` 10s hero clips,
  and 4-track FFmpeg 1080p compilation with synthetic HUD overlays disabled.
  Use when the user asks to turn a script into a finished YouTube video,
  compile narration/audio/panels, or run the full saga production pipeline.
---

# YouTube Video Compiler (Master 6-Stage $0 Saga Pipeline)

Turn any `youtube-script-writer` story folder (`00_master_bible.md`, `parts/part_XX.md`, `FULL_SCRIPT.md`, `teaser_short.md`) into a finished **`1920x1080` `30 fps` YouTube feature video** and **`1080x1920` vertical Teaser Short**, using our modular global AI Studio `/browser` skills and **4-Track Cinema Audio Engine**.

## Modular Skill & Asset Map

- **Stage 1 — Storyboard & Cue Parser**: [scripts/parse_storyboard.py](./scripts/parse_storyboard.py)
- **Stage 2 — Script-to-Audio (`$0` AI Studio TTS via `/browser`)**: Global skill **`aistudio-script-to-audio`** (`~/.gemini/config/skills/aistudio-script-to-audio/SKILL.md`) + [scripts/generate_tts.py](./scripts/generate_tts.py)
- **Stage 3 — Free BGM, Ambience & SFX (`$0` via `/browser`)**: [references/browser-workflows.md](./references/browser-workflows.md) (YouTube Studio Audio Library)
- **Stage 4 — Manhwa Panels & Character Sheets (`$0` AI Studio via `/browser`)**: Global skill **`aistudio-manhwa-image-gen`** (`~/.gemini/config/skills/aistudio-manhwa-image-gen/SKILL.md`) + optional [scripts/plan_video_clips.py](./scripts/plan_video_clips.py) (`gemini-omni-1.2-flash` 10s hero clips)
- **Stage 5 — 4-Track FFmpeg Video Compiler**: [scripts/compile_video.py](./scripts/compile_video.py)
- **Optional Legacy HUD Renderer (Disabled by Default)**: [scripts/render_hud_cards.py](./scripts/render_hud_cards.py) *(only if `--enable-synthetic-hud` is explicitly requested)*

## Production Standards (Learned & Corrected)

1. **Authentic Korean Webtoon / Manhwa Visuals (Zero Synthetic Bottom HUD Boxes)**:
   - **NO Synthetic Pillow HUD Cards**: External dark rectangular overlay cards at the bottom of the frame are **disabled by default** in `compile_video.py`.
   - **Diegetic In-Scene Status Windows**: All `[ON-SCREEN / QUANT LEDGER]` alerts are rendered directly inside the manhwa artwork as **translucent glowing cyan/blue 3D holographic windows floating in front of the character's hand/chest** (neon cyan borders, gold corner filigree, stat icons, drifting mana motes).
   - **Dense Room-Flow Pacing & Zero Random Repeats**: `parse_storyboard.py` auto-subdivides narrative holds at **`--max-panel-words 32`** (~8–12s max per panel) and Shorts at **`--short-max-panel-words 18`** (~4–7s) so visuals track every speaker turn, gesture, prop, and reaction. `compile_video.py` enforces 100% exact scene-matched panels (zero silent random fallbacks).
   - **Reference-Channel Canvas Framing**: `16:9` sharp bordered manhwa panel card composited over a full-bleed Gaussian-blurred darkened copy of the same art, with continuous gentle Ken Burns pan/zoom and clean hard cuts, plus optional `10s` Start->End `gemini-omni-1.2-flash` hero `.mp4` drop-ins.
   - **Era/Theme Lock**: Every image prompt locks the story's era/architecture and forbids modern props/clothing, verified via `read_file` spot-checks.
2. **4-Track Cinema Audio Engine**:
   - **Track 1 — Narration VO (`-14 LUFS`)**: Strictly synthesized via **`aistudio-script-to-audio`** (`gemini-3.8-flash-tts`, `Storyteller -> Enzo`, `Narration` style, `Temperature 0.85`). **NEVER silently fall back to `edge-tts`** without explicit user permission.
   - **Track 2 — Continuous Environment Ambience (`-31 dB`)**: Weather & room-tone beds (`rain_hall`, `gate_crowd`, `cave_dungeon`, `storm_siege`, `quiet_study`) crossfaded per scene.
   - **Track 3 — Gentle Instrumental BGM (`-28 dB`)**: Non-fatiguing mood beds switched on `[BGM SHIFT]`, ducked beneath speech and cut to `-60 dB` on `[SFX: Silence]` / `[PAUSE]` moments.
   - **Track 4 — Chained Spot SFX (`-15 dB`)**: Multi-step `[SFX: A -> B -> C]` Foley impacts staggered cleanly + procedural UI ledger chimes if missing.
3. **Disk-Safe & RAM-Safe Execution**:
   - Always check `df -h` before encoding (`>=2.5 GB` free for a single part, `>=6 GB` for multi-hour concat).
   - Keep heavy browser tabs strictly limited (1 tab for AI Studio TTS or `gemini-omni-1.2-flash` video; max 1–2 tabs for `gemini-nano-banana-2.1` images) to prevent Chromium renderer crashes on <=16 GB RAM hosts.
   - Render Part-by-Part (`p01.mp4` .. `p10.mp4` at `-crf 23/24`), then lossless stream-copy concatenate (`-f concat -c copy`) into `FINAL_VIDEO.mp4`.

---

## 6-Stage Workflow

Execute every stage in order inside `<story-dir>/production/`.

### Stage 1: Preflight & Dense Storyboard Parsing

1. Verify `ffmpeg`, `ffprobe`, `uv`, and free disk space (`df -h <story-dir>`).
2. Run the parser to build `production_manifest.json`, AI Studio TTS chunks, diegetic manhwa image prompts, and the 4-track audio shopping list:

```bash
uv run --script ~/.gemini/config/skills/youtube-video-compiler/scripts/parse_storyboard.py \
  "<story-dir>" --parts all --include-short --max-panel-words 32 --short-max-panel-words 18
```
*(Pass `--parts 1` for a Part 1 pilot, or `--parts all` for a full 10-part saga.)*

**Completion criterion**: `production_manifest.json`, `audio/tts_chunks/*_aistudio.txt`, `image_prompts.md`, `character_sheet_prompts.md`, and `audio_shopping_list.md` exist with zero dropped spoken paragraphs.

### Stage 2: Script-to-Audio (`aistudio-script-to-audio` via `/browser`)

Activate **`aistudio-script-to-audio`** (`~/.gemini/config/skills/aistudio-script-to-audio/SKILL.md`):
1. Check missing chunks via `check_audio_progress.py`.
2. Synthesize every missing chunk on Google AI Studio (`gemini-3.8-flash-tts`, **`Enzo`**, **`Narration`**, **`Temperature 0.85`**) via `/browser`, moving each `.wav` immediately to `production/audio/raw_wav/<chunk_id>.wav` and verifying with `ffprobe`.
3. Assemble & normalize part-by-part:
   ```bash
   uv run --script ~/.gemini/config/skills/youtube-video-compiler/scripts/generate_tts.py \
     "<story-dir>" --mode assemble-wavs --parts p01 --include-short
   ```

**Completion criterion**: Normalized `-14 LUFS` MP3s (`audio/parts/pXX.mp3`, `teaser_short.mp3`), exact `audio_timings.json`, and calibrated `CHAPTER_TIMESTAMPS_FINAL.txt`.

### Stage 3: Harvest Free BGM, Environment Ambience & SFX (`/browser`)

Follow [references/browser-workflows.md](./references/browser-workflows.md) Section 2 using the `browser` subagent against YouTube Studio Audio Library (strictly `NO_COST` / `YouTube Audio Library License`) to populate `assets/bgm/`, `assets/ambience/`, and `assets/sfx/`.

### Stage 4: Manhwa Character Sheets, Dense Panels & Optional 10s Hero Clips (`aistudio-manhwa-image-gen` via `/browser`)

Activate **`aistudio-manhwa-image-gen`** (`~/.gemini/config/skills/aistudio-manhwa-image-gen/SKILL.md`):
1. Generate & lock character reference sheets in `production/assets/characters/` first.
2. Check missing panels via `check_panel_progress.py`.
3. Generate all room-synced manhwa panels (including **diegetic cyan holographic status windows** and **multi-tier comic strips**) in Google AI Studio **`Nano Banana 2.1` (`gemini-nano-banana-2.1`)** with character sheets attached and temporal chaining enabled. Spot-check batches via `read_file`.
4. *(Optional, quota-aware)* Plan & animate 10s Start->End hero clips for cold opens/climaxes using `plan_video_clips.py` -> Google AI Studio `gemini-omni-1.2-flash` (strictly 1 tab at a time; gracefully skip if daily HTTP `429` quota is reached).
5. Generate 2–3 high-contrast `1280x720` launch thumbnails in `production/assets/thumbnails/`.

### Stage 5: Compile Video & Teaser Short (`compile_video.py`)

```bash
uv run --script ~/.gemini/config/skills/youtube-video-compiler/scripts/compile_video.py \
  "<story-dir>" --parts p01 --include-short
```
*(Synthetic Pillow HUD overlays are disabled by default. For full multi-part sagas, compile part-by-part or pass `--parts all --concat-final` to stream-copy concat `p01.mp4`..`p10.mp4` into `FINAL_VIDEO.mp4`.)*

### Stage 6: Technical & Visual Audit (+ Optional Unlisted Draft Upload)

1. Verify streams & broadcast loudness (`ffprobe` + `ebur128`):
   ```bash
   ffprobe -v error -show_format -show_streams "<story-dir>/production/rendered/p01.mp4"
   ffmpeg -i "<story-dir>/production/rendered/p01.mp4" -af ebur128=framelog=quiet -f null -
   ```
2. Extract 4–6 keyframe snapshots (`0:05`, `0:20`, a diegetic status window beat, mid-video) and inspect via `read_file` to confirm zero synthetic bottom HUD boxes, clean manhwa framing, era-accurate visuals, and zero broken frames.
3. Only when explicitly requested by the user, follow [references/browser-workflows.md](./references/browser-workflows.md) Section 5 to upload an **Unlisted** draft in YouTube Studio (never auto-publish publicly).
