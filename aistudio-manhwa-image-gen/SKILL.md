---
name: aistudio-manhwa-image-gen
description: >-
  Generates consistent Korean webtoon / manhwa character reference sheets,
  dense room-synced story panels with diegetic glowing cyan holographic status
  windows, multi-tier comic strips, and YouTube thumbnails at $0 cost using
  the /browser subagent on Google AI Studio (gemini-nano-banana-2.1). Use
  whenever the user asks to generate manhwa/webtoon images, panels, character
  sheets, or thumbnails via AI Studio / browser.
---

# AI Studio Manhwa Image Generator (`gemini-nano-banana-2.1` via `/browser`)

Generate sharp, consistent Korean webtoon / manhwa character sheets, dense sequential story panels, and launch thumbnails at **$0 cost** using Google AI Studio Playground's **`Nano Banana 2.1` (`gemini-nano-banana-2.1`)** via the `browser` subagent (`invoke_subagent` with `TypeName="browser"`).

## Asset Map
- Copy-pasteable prompt templates & anti-drift checklist: [references/prompt-templates.md](./references/prompt-templates.md)
- Resumable panel progress & `~/Downloads/` checker: [scripts/check_panel_progress.py](./scripts/check_panel_progress.py)

---

## Visual Standard (Learned & Corrected From Live Reviews)

1. **NO Synthetic External HUD Cards**:
   - NEVER rely on external black rectangular Pillow overlays slapped onto the bottom of the video.
   - Whenever a scene includes a system alert, stat check, or quant ledger (`[ON-SCREEN / ...]`), render it **diegetically inside the artwork itself**: a **translucent glowing cyan/blue holographic status window floating in 3D perspective** right in front of the character's hand or chest, with neon cyan borders, gold corner filigree, clean stat icons/progress bars, and drifting mana motes.
2. **Dense Room-Flow Pacing (Match What Is Actually Happening)**:
   - Never hold one static panel for 40+ seconds while multiple actions happen in the room.
   - Panels must track every **25–35 words (~8–12 seconds)** of narration: speaker turns, facial reactions, hand gestures (tapping a ledger, gripping a shield, drawing a bowstring, sweating), and prop close-ups.
   - For rapid action/reaction sequences, use **multi-tier vertical webtoon comic strips** (e.g., top panel wide action, middle panel close-up smirk/reaction, bottom panel footwork/movement separated by clean comic gutters).
3. **Strict Setting & Era Lock (Anti-Drift Guardrail)**:
   - Every prompt MUST explicitly anchor the world's era, lighting, and architecture (e.g., *dark-fantasy medieval candlelit guild hall, oak tables, rough stone walls, wool tunics, leather ledgers*).
   - Explicitly forbid out-of-theme props (*ZERO modern office chairs, ZERO glass skyscrapers, ZERO neckties/suits, ZERO glowing computer monitors*).
4. **Character Identity Lock**:
   - Always generate locked character reference sheets into `production/assets/characters/<slug>.png` FIRST, and attach the active character sheet(s) at the start of every AI Studio scene chat.

---

## Hard Guardrails (Browser Stability & Download Hygiene)

1. **Model**: Always select **`Nano Banana 2.1` (`gemini-nano-banana-2.1`)** in Google AI Studio Playground (`Images`). It delivers sharper linework, better character consistency, and cleaner diegetic UI rendering than Gemini Web.
2. **RAM-Safe Concurrency**: Run **1 to 2 AI Studio image tabs max** on <=16 GB RAM hosts. Never spawn 3+ simultaneous heavy media tabs (prevents Chromium renderer crashes / `ECONNREFUSED`).
3. **Exact Timestamp Download Mapping**:
   - AI Studio saves files as `~/Downloads/Generated Image ... .jpg` (or `.png`).
   - Record the exact `HH:MM:SS` before clicking Download, wait 2–3 seconds, and immediately move & rename the newest file to `production/assets/panels/<panel_id>.jpg` before generating the next panel in that tab.
4. **Mandatory Visual QA**:
   - After every batch of **6–10 panels**, inspect spot-check panels directly via `read_file` to catch off-theme modern props, character face drift, or garbled holographic windows immediately and regenerate any flawed panel before moving on.

---

## Step-by-Step Workflow

### Step 1: Check Missing Panels & Prompts

```bash
python3 ~/.gemini/config/skills/aistudio-manhwa-image-gen/scripts/check_panel_progress.py \
  "<story-dir>" --parts p01
```

### Step 2: Phase A — Generate Locked Character Sheets First

1. Open `https://aistudio.google.com/` -> Playground -> `Images` -> **`Nano Banana 2.1` (`gemini-nano-banana-2.1`)**.
2. Using prompts from `production/character_sheet_prompts.md` and the template in [references/prompt-templates.md](./references/prompt-templates.md), generate each core character sheet.
3. Save into `production/assets/characters/<slug>.png` (or `.jpg`) and visually verify every sheet with `read_file`.

### Step 3: Phase B — Reference-Anchored Scene Panel Batches (`/browser` Subagent)

1. Start a fresh **`Nano Banana 2.1`** chat per scene block (every ~10–15 panels so context stays crisp).
2. Attach the relevant `production/assets/characters/*.png` reference sheets on the first turn.
3. For each panel in `production/image_prompts.md`:
   - Apply the Global Manhwa Style Directive + Era Lock from [references/prompt-templates.md](./references/prompt-templates.md).
   - **Sequential Multi-Turn Image-to-Image Conditioning**:
     - Keep consecutive panels in the **same active AI Studio chat thread**. In `gemini-nano-banana-2.1`, each generated panel in the conversation history acts as a visual anchor for the next generation.
     - Include explicit temporal chaining:
       *"Direct temporal continuation 3 seconds later from the exact previous generated panel in this same room, keeping the character's facial geometry, clothing, lighting, and camera axis 100% consistent, now showing: [action/reaction]..."*
     - If starting a fresh chat tab for a new scene block, attach **both** the Character Sheet AND the **immediately preceding panel image** (`production/assets/panels/<previous_panel_id>.jpg`) as input images so the model preserves identical line weight, color palette, and character details across tab boundaries.
   - If the panel includes a system/ledger cue, include the **Diegetic Cyan Holographic Window** template.
   - Click Download (with `watch_downloads.py --type image --parts <pXX>` running in the background to auto-move `Generated Image*.jpg` -> `production/assets/panels/<panel_id>.jpg`), then immediately prompt the next panel.
4. Visually spot-check the batch via `read_file` and regenerate any panel that breaks theme or character consistency.

### Step 4: Phase C — High-Contrast Launch Thumbnails

- Generate 2–3 `16:9` (`1280x720`) launch thumbnails into `production/assets/thumbnails/thumb_01.jpg` .. `thumb_03.jpg` using the Thumbnail template in [references/prompt-templates.md](./references/prompt-templates.md).
