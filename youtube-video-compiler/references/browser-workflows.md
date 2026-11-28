# Browser Automation Runbooks for `youtube-video-compiler`

Use the `browser` subagent (`invoke_subagent` with `TypeName="browser"`) for all web-tool workflows below. Always respect login/CAPTCHA boundaries: if a login prompt or CAPTCHA appears, stop cleanly and ask the user.

---

## 1. Google AI Studio Speech Playground (`$0` `gemini-3.8-flash-tts`)

> **Dedicated Global Skill (Single Source of Truth)**:
> Always read and execute **`aistudio-script-to-audio`** (`~/.gemini/config/skills/aistudio-script-to-audio/SKILL.md`) for all narration synthesis!
> - **Locked Recipe**: `gemini-3.8-flash-tts` -> Single-speaker -> **Storyteller `Enzo`** -> **`Narration`** style -> **`Temperature 0.85`** -> immediate timestamped `.wav` move to `production/audio/raw_wav/<chunk_id>.wav` -> `ffprobe` validation -> `generate_tts.py --mode assemble-wavs` (`-14 LUFS`).
> - **Hard Rule**: NEVER silently fall back to `edge-tts` without explicit user permission.

---

## 2. YouTube Studio Audio Library (`$0` BGM, Ambience & SFX)

- **URL**: `https://studio.youtube.com/` -> confirm target channel (e.g., **Apex Saga Studio**, `/channel/UC09hieAZJIfijxvILIE5UmA/creator_music`) -> open **Audio library** (`/creator_music/search`, `/creator_music/sfx`, or classic `/music`).
- **License Filter**: Strictly verify **`YouTube Audio Library License`** / **`NO_COST`** (zero attribution hassle, 100% monetization-safe).
- **Standard 5 BGM Slots** (`production/assets/bgm/`):
  1. `tension.mp3` — dark atmospheric cello/piano suspense (hooks, audits, ambushes)
  2. `mercantile.mp3` — steady rhythmic light-suspense / plucked strings (building, logistics, planning)
  3. `heist.mp3` — sleek low-key jazzy/pulse instrumental (negotiations, trading floors, schemes)
  4. `dread.mp3` — deep sub-bass dark ambient / solemn strings (catastrophe, siege, grief)
  5. `finale.mp3` — warm acoustic guitar / resonant cinematic strings (resolutions, epilogues)
- **Standard 5 Environment Ambience Slots** (`production/assets/ambience/` via `/creator_music/sfx` -> Ambience/Weather):
  1. `rain_hall.mp3` — rain on roof / soft indoor fireplace room tone
  2. `gate_crowd.mp3` — distant outdoor market/crowd murmur + wind
  3. `cave_dungeon.mp3` — subterranean cave wind / dripping echo
  4. `storm_siege.mp3` — heavy rain downpour + distant thunder
  5. `quiet_study.mp3` — subtle interior room tone / distant clock or marble hall air
- **Core Spot SFX Pack** (`production/assets/sfx/` via `/creator_music/sfx`):
  - Download short clean `.mp3` hits matching `production/audio_shopping_list.md` (`wood_crack`, `heartbeat`, `coins`, `parchment`, `wax_stamp`, `door_slam`, `bowstring`, `sword_clang`, `portal_shatter`, `bells`, `hoofbeats`, `clock_tick`, `crowd_gasp`, `gavel`).
  - Move every downloaded file from `~/Downloads/` straight to its exact slug path immediately so filenames never collide.

---

## 3. Google AI Studio Image Generation (`$0` `gemini-nano-banana-2.1`)

> **Dedicated Global Skill (Single Source of Truth)**:
> Always read and execute **`aistudio-manhwa-image-gen`** (`~/.gemini/config/skills/aistudio-manhwa-image-gen/SKILL.md`) and its [prompt-templates.md](../../aistudio-manhwa-image-gen/references/prompt-templates.md) for all character sheets, room-synced manhwa panels, diegetic cyan holographic status screens, multi-tier comic strips, and thumbnails!
> - **RAM-Safe Limit**: Max 1–2 AI Studio image tabs on <=16 GB RAM hosts; immediate timestamp-mapped move to `production/assets/panels/<panel_id>.jpg`; mandatory `read_file` visual QA every 6–10 panels.

---

## 4. Google AI Studio Video Interpolation (`$0` `gemini-omni-1.2-flash` — Start + End Frame 10s Hero Clips)

- **URL**: `https://aistudio.google.com/prompts/new_chat?model=gemini-omni-1.2-flash`
- **RAM & Quota Guardrails**:
  - Open **one fresh chat tab at a time** and close each finished tab before opening the next (prevents Chrome renderer crashes on <=16 GB RAM hosts).
  - Free-tier daily quota typically caps at ~2–3 clips (`HTTP 429 RESOURCE_EXHAUSTED`). Reserve `gemini-omni-1.2-flash` for cold opens and key climaxes; if `429` occurs, stop cleanly and let `compile_video.py` render the remaining beats with smooth Ken Burns manhwa pans.
- **Pre-Step**: Run `plan_video_clips.py` to generate `production/video_clip_jobs.json` pairing each hero beat's `start_image` (`panel[i]`), `end_image` (`panel[i+1]`), and exact spoken narration.
- **Exact UI Settings**:
  1. Attach **Start image first**, then **End image second** via `+ -> Upload files`.
  2. Set **Video duration** `<= 10` seconds (2-frame interpolation rejects >10s; use `10s` for long beats or `7–8s` for short beats).
  3. Set **Video Resolution** to **`720p`** (or `1080p`) and **Aspect ratio** to **`9:16`** (Shorts) or **`16:9`** (long-form).
  4. Prompt: *"Start from the first attached frame and transition smoothly to the second attached frame, matching this action: [narration beat]. Preserve character faces, era-accurate lighting, and any diegetic cyan holographic screen cleanly."*
  5. Download via `button[aria-label="Download video"]`, wait 4s, record exact `HH:MM:SS` timestamp, and move to `production/assets/clips/<job_id>.mp4`.

---

## 5. YouTube Studio Draft Upload (Unlisted Only)

- **URL**: `https://studio.youtube.com/channel/<CHANNEL_ID>/videos`
- Click **Create -> Upload videos** -> select `FINAL_VIDEO.mp4` (or `TEASER_SHORT.mp4`).
- Fill Title, Description (`00_master_bible.md`), calibrated chapters (`CHAPTER_TIMESTAMPS_FINAL.txt`), upload thumbnail from `assets/thumbnails/`, set **Visibility = Unlisted** (never Public automatically), and report the draft URL to the user for final inspection.
