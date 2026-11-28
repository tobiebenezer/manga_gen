---
name: youtube-script-writer
description: >-
  Creates original YouTube production scripts (Narrative/Manhwa Recaps, standard
  long-form, and Shorts) matched to a reference YouTube video, channel, or saved
  creator Style Blueprint. Use when the user shares a YouTube video or channel
  URL/handle to model, asks to write a YouTube script in a creator's style, or
  wants to build, blend, or refresh a creator Style Blueprint.
---

# YouTube Script Writer

Turn any reference YouTube video, channel, or saved **Style Blueprint** into an original, read-aloud **Full Production Script** (spoken narration + visual/B-roll/panel/SFX cues + packaging).

## Asset Map

- Fetcher CLI: [scripts/fetch_youtube.py](./scripts/fetch_youtube.py)
- Multi-hour script assembler: [scripts/assemble_script.py](./scripts/assemble_script.py)
- Style analysis rubric: [references/style-analysis-rubric.md](./references/style-analysis-rubric.md)
- Production script templates: [references/script-templates.md](./references/script-templates.md)
- Read-aloud & anti-slop audit: [references/anti-slop-checklist.md](./references/anti-slop-checklist.md)
- Cached creator profiles: `./profiles/` (list before fetching to reuse existing blueprints)

## Workflow

Select a path from the request. For an original premise, use the supplied style or a bundled profile and begin with a beat sheet. For existing scripts, preserve the approved narration and go to assembly. Use reference extraction only when reference analysis is requested. Put spoken prose on its own lines and bracketed PANEL, ON-SCREEN, MOTION, SFX and BGM SHIFT cues on separate lines. Deliver even a single production part in parts/part_01.md. Budget spoken time per section including dedicated pauses.

### Step 1: Intake & Mode Detection

Identify five inputs from the user's request:
1. **Reference**: saved profile slug in `./profiles/`, YouTube video URL, YouTube channel URL/handle, or a blend of profiles.
2. **Topic / Source Material**:
   - *Original mode*: user provides a premise, topic, or trope prompt.
   - *Adaptation mode*: user supplies manhwa/novel chapters, plot notes, or an outline to adapt into spoken narration.
3. **Format Mode** (auto-detect from reference or prompt):
   - `narrative-recap`: serialized manhwa/anime/story recaps, motion comics, narrated fiction.
   - `long-form`: essays, explainers, tutorials, commentary (3–30+ min).
   - `shorts`: vertical short-form (<60s).
4. **Target Duration, Scale & Language**:
   - **Quick / Single-Part (`<=20 min`)**: Shorts (`45–58s`), standard long-form (`8–15 min`), or a single Part 1 recap pilot (`15–20 min`).
   - **Multi-Hour Saga (`>20 min`, e.g., `1h`, `3.5h`, `6h`, `12h [COMPLETED]`)**: Matches real binge-length manhwa/story recap channels (`Hunter Manhwa` ~3.5h, `KNK Studio` ~1.5–7h, `Hot Manhwa Recap` ~1.2–12h). Uses the **Multi-Hour Saga Pipeline** in Steps 4–5.
   - If duration is unspecified for `narrative-recap`, clarify whether the user wants a **full multi-hour saga** (e.g., 3h or 12h built Part-by-Part into files) or a **single 15–20 min Part 1 pilot** first. Match the requested language (or reference language).
5. **Output Mode**: default to **Full Production Script** (narration + visual/SFX cues + packaging). For Multi-Hour Sagas, `assemble_script.py` automatically outputs **both** `FULL_SCRIPT.md` and clean `FULL_NARRATION_TTS.txt`.

If the topic/source material (or saga vs. pilot duration choice) is missing, ask **one** concise clarifying question before proceeding.

**Completion criterion**: All five intake parameters are resolved (or one focused question has been asked).

### Step 2: Reference Extraction (or Profile Load)

1. Check `./profiles/` first. If a matching `<channel-slug>.md` already exists and the user did not ask to refresh it or model a specific new video URL, load that Style Blueprint and skip to Step 4.
2. Otherwise run the self-contained fetcher script via `uv`:

```bash
uv run --script ./scripts/fetch_youtube.py "<URL>" \
  --mode auto \
  --format auto \
  --count 3 \
  --sort mixed \
  --output /tmp/yt_style_fetch.json
```

- For a **single video** (including `&t=XXs` timestamps), `--mode auto` fetches full metadata, chapters, full-transcript telemetry, and either the complete transcript (<=20 min) or bounded representative windows (>20 min) plus a dedicated focus window around `&t=`.
- For a **channel**, `--sort mixed --count 3` samples top-performing and recent videos, skipping videos without captions automatically.
- **Fallback**: If YouTube returns `NO_TRANSCRIPT` or blocks automated access, do **not** invent a creator's style. Report the error code and ask the user to paste a 3–5 minute transcript excerpt or supply another video URL.

**Completion criterion**: Either a cached `./profiles/<slug>.md` is loaded, OR `/tmp/yt_style_fetch.json` contains telemetry and transcript windows for >=1 video (single-video mode) or >=2 videos (channel mode).

### Step 3: Style Blueprint Synthesis

Read [references/style-analysis-rubric.md](./references/style-analysis-rubric.md) and extract every rubric dimension from the fetched JSON.
- Ground every claim in **measured telemetry** (WPM, duration, POV pronoun ratio, punctuation/cadence) and **short structural evidence quotes** (never generic adjectives like "engaging" or "fast-paced" without numbers/examples).
- Save or update `./profiles/<channel-slug>.md` whenever a channel (or channel + key reference videos) is analyzed so future scripts reuse it without re-fetching.

**Completion criterion**: Every section in the rubric is populated with concrete evidence from the fetched data, and channel profiles are persisted to `./profiles/<channel-slug>.md`.

### Step 4: Packaging, Story Bible & Beat Sheet

Before drafting prose:
1. Compute the **Word-Count Budget**: `target_minutes × creator_WPM` (spoken words only, excluding `[BRACKETED]` cues).
2. Create **3–5 Title + Thumbnail concept pairs** strictly following the blueprint's packaging formula.
3. Choose the architecture based on target runtime:
   - **Single-Part (`<=20 min`)**: Build a Timestamped Beat Sheet (plus a compact Story Bible for `narrative-recap`) placing micro-cliffhangers every 2–4 minutes.
   - **Multi-Hour Saga (`>20 min`, e.g., `1–12+ hours`)**: Read **Template 1B** in [references/script-templates.md](./references/script-templates.md) and create `<workspace>/<story-slug>/`:
     - `00_master_bible.md`: full cast bible, hard system/power rules, macro arcs, and a **Part-by-Part Plan** dividing the total runtime into **~15–20 minute Parts** (`part_word_budget = part_minutes × creator_WPM`, e.g., ~10–12 Parts for 3.5h, ~36–40 Parts for 12h).
     - `01_continuity_state.md`: initialized live state ledger (money/stats/location/threats/last-2-sentences handoff).

**Completion criterion**: Word budget, Title/Thumbnail concepts, and Beat Sheet (or `00_master_bible.md` + `01_continuity_state.md` for Multi-Hour Sagas) are locked.

### Step 5: Draft, Story-Review, Reader-Sim & Assemble

1. Read the matching template in [references/script-templates.md](./references/script-templates.md) and [references/anti-slop-checklist.md](./references/anti-slop-checklist.md), checking economy, continuity and clarity of spoken delivery.
2. **Single-Part (`<=20 min`)**:
   - Draft the complete script in one pass.
   - Run a **Dual Verification Pass** before delivery:
     1. **`story-review` (editorial pass)**: check structure, POV/tense lock, character voice distinction, math/continuity, and copyedit cleanliness.
     2. **`reader-sim` (listener pass)**: read as a first-time YouTube viewer/listener matching the target channel's audience, checking where attention holds vs. drifts across Transportation, Aesthetic, Social Simulation, Flow, and Curiosity.
   - Fix every convergence issue and verify spoken word count within **±15%** of budget.
3. **Multi-Hour Saga (`>20 min`)**:
   - Draft **sequentially Part-by-Part** into `<workspace>/<story-slug>/parts/part_01.md` .. `part_NN.md`.
   - Before drafting `part_XX.md`, read `00_master_bible.md` + `01_continuity_state.md` so names, stats, wealth, defeated rivals, and the exact last 2 spoken sentences carry over seamlessly.
   - Run the Read-Aloud & Anti-Slop Audit on each part, then immediately update `01_continuity_state.md`.
   - After drafting all parts (or at Arc milestones), run **`story-review`** (continuity/math/voice/line) and **`reader-sim`** (first-time binge-listener tracking middle-act attention and climax payoff) lanes, synthesize into `REVIEW_REPORT.md`, and revise weak spots before final assembly.
   - Run the assembler to verify exact spoken word counts, runtime math, and generate production + TTS files:

```bash
uv run --script ./scripts/assemble_script.py "<workspace>/<story-slug>" \
  --wpm <creator_WPM> \
  --target-part-minutes <part_minutes> \
  --target-total-minutes <total_minutes>
```

   - This produces `FULL_SCRIPT.md`, `FULL_NARRATION_TTS.txt` (cues stripped for voiceover/TTS), and `CHAPTER_TIMESTAMPS.txt` (ready for YouTube descriptions).

**Completion criterion**: Every drafted part passes `story-review`, `reader-sim`, and the Read-Aloud Audit within ±15% word budget, zero originality or punctuation-tell violations exist, and for Multi-Hour Sagas `assemble_script.py` exits `0` with verified runtime output.
