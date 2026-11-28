---
name: aistudio-script-to-audio
description: >-
  Converts YouTube scripts and parsed narration chunks into broadcast-ready
  (-14 LUFS) narration audio at $0 cost using the /browser subagent on Google
  AI Studio Speech Playground (gemini-3.8-flash-tts, Storyteller -> Enzo,
  Narration style, Temperature 0.85). Use whenever the user asks to generate
  narration audio, voiceover, TTS, or script-to-audio via AI Studio / browser.
---

# AI Studio Script-to-Audio (`gemini-3.8-flash-tts` via `/browser`)

Synthesize consistent, audiobook-grade narration from any script or `youtube-video-compiler` chunk queue (`production/audio/tts_chunks/*_aistudio.txt`) at **$0 cost** using Google AI Studio's Speech Playground via the `browser` subagent (`invoke_subagent` with `TypeName="browser"`).

## Locked Production Settings (Zero Voice Drift)

Always enforce these exact settings on every single session and chunk:

| Parameter | Locked Value | Notes |
| :--- | :--- | :--- |
| **Playground URL** | `https://aistudio.google.com/generate-speech?model=gemini-3.8-flash-tts` | Free with signed-in Google account; zero API key required. |
| **Model** | `gemini-3.8-flash-tts` | 24 kHz 16-bit mono PCM `.wav` output. |
| **Mode** | **Single-speaker** | Do NOT click `+ Add speech block` unless explicitly producing a dual-speaker screenplay. |
| **Voice** | **Storyteller -> `Enzo`** | Found in **Favorites** or **Storyteller** category. |
| **Style** | **`Narration`** | *"commanding, rich vocal modulation, dramatic pauses"* |
| **Temperature** | **`0.85`** | Prevents pacing/tone drift across 50+ chunks in multi-hour sagas. |
| **Target Loudness** | **`-14 LUFS`** (`128 kbps` MP3) | Normalized & stitched via `generate_tts.py --mode assemble-wavs`. |

### Verified Inline Expression Tags
Keep only verified `gemini-3.8-flash-tts` expression tags in chunk text (at most 1 vocal tag per paragraph):
- `<short pause>`, `<long pause>`, `<chuckles>`, `<whispers>`, `<sighs>`, `<cough>`, `<gasp>`, `<grunt>`, `<snort>`, `<exhales>`, `<throat-clearing>`, `<heavy breath>`

---

## Hard Guardrails (Lessons Learned)

1. **NEVER Silently Fall Back to `edge-tts`**: Do NOT switch to `edge-tts` or another TTS engine without explicit user approval. If Google AI Studio requires login, hits a CAPTCHA, or throws an error, stop and report it cleanly to the user.
2. **Single-Tab Sequential Execution**: Run **one AI Studio TTS tab** at a time. Never open multiple simultaneous Speech Playground tabs (prevents `~/Downloads/` filename collisions and Chromium renderer OOM crashes on <=16 GB RAM hosts).
3. **Immediate Timestamped File Move**: After every single chunk download, immediately move and rename the newest `.wav` from `~/Downloads/` into `<story-dir>/production/audio/raw_wav/<chunk_id>.wav` BEFORE pasting the next chunk.
4. **Immediate `ffprobe` Validation**: Verify every saved `.wav` has `duration > 3.0s` and valid audio streams before marking the chunk complete.

---

## Step-by-Step Workflow

### Step 1: Check Resumable Progress

Run the bundled progress checker to see which chunks are already synthesized and which are missing:

```bash
python3 ~/.gemini/config/skills/aistudio-script-to-audio/scripts/check_audio_progress.py \
  "<story-dir>" --parts p01,p02
```
*(Omit `--parts` or pass `--parts all` to inspect every part in `production_manifest.json`.)*

If `production_manifest.json` or `audio/tts_chunks/` does not exist yet, run `parse_storyboard.py` from `youtube-video-compiler` first.

### Step 2: Browser Automation Loop (`/browser` Subagent)

Invoke the `browser` subagent (`TypeName="browser"`) with these exact instructions:

1. **Open & Configure Session (Once per Tab)**:
   - Navigate to `https://aistudio.google.com/generate-speech?model=gemini-3.8-flash-tts`.
   - If a Google sign-in or CAPTCHA appears, stop immediately and ask the user to sign in.
   - Click **`Create new dialog`**.
   - Click **`Speaker 1 - ...`** -> select **`Enzo`** (under Favorites or Storyteller) -> click **`Close panel`**.
   - Click **`Style`** -> select **`Narration`** (*"commanding, rich vocal modulation, dramatic pauses"*).
   - Expand **`Model settings`** -> set **`Temperature`** to **`0.85`**.
2. **Per-Chunk Synthesis Loop (Zero Ping-Pong)**:
   - Start `watch_downloads.py --type audio --parts <pXX>` in the background so every `.wav` is automatically moved and `ffprobe`-verified into `raw_wav/<chunk_id>.wav`.
   - For each missing `<chunk_id>`: Clear **`Speech block text`** -> Paste `<chunk_id>_aistudio.txt` -> Click **`Run`** -> Wait for duration > `0:00` -> Click **Download** -> Immediately proceed to next chunk.
   - *(Note: If Chrome blocks the 2nd download, allow Automatic Downloads for `aistudio.google.com` once in Chrome settings so you never have to reload or re-select `Enzo`.)*
3. **Part-by-Part Checkpointing**:
   - Complete one full Part (e.g., `p02_c01` .. `p02_c07`) and assemble it before moving to the next Part so progress is always locked on disk.

### Step 3: Normalize (`-14 LUFS`), Stitch & Lock Timings

Once all raw `.wav` chunks for a part (or `teaser_short`) are saved in `production/audio/raw_wav/`, run:

```bash
uv run --script ~/.gemini/config/skills/youtube-video-compiler/scripts/generate_tts.py \
  "<story-dir>" --mode assemble-wavs --parts p02
```
*(Add `--include-short` when assembling `teaser_short`.)*

**Completion Criteria**:
- All required `<chunk_id>.wav` files exist in `production/audio/raw_wav/` and pass `ffprobe`.
- Normalized `-14 LUFS` MP3s exist in `production/audio/parts/<part_id>.mp3`.
- `production/audio_timings.json` and `production/CHAPTER_TIMESTAMPS_FINAL.txt` are updated with exact `ffprobe` durations.
