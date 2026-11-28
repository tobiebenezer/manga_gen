# Manhwa Prompt Templates & Anti-Drift Checklist (`gemini-nano-banana-2.1`)

## Global Style & Era Lock (Append to Every Scene Panel)

```text
Dark fantasy Korean webtoon / manhwa illustration, crisp expressive ink linework, dramatic chiaroscuro rim lighting, rich painterly shading. Strictly medieval dark-fantasy world (candlelit stone/timber guild halls, wool/leather attire, parchment ledgers, iron shields, cobblestones). ZERO modern props, ZERO office furniture, ZERO business suits, ZERO computer screens, ZERO external dark banner boxes, ZERO watermarks.
```

---

## 1. Character Reference Sheet Template (`production/assets/characters/<slug>.png`)

```text
Dark fantasy Korean webtoon / manhwa character reference sheet of [CHARACTER NAME] ([AGE, BUILD, HAIR, EYES, SIGNATURE OUTFIT, SCARS/PROPS]). Clean front portrait + 3/4 upper-body pose side by side on a neutral dark-slate studio background. Sharp dark ink linework, dramatic rim lighting, consistent facial geometry. ZERO text, ZERO labels, ZERO speech bubbles, ZERO watermarks.
```

---

## 2. Room-Flow Sequential Panel Template (Temporal & Image-to-Image Chaining)

Use for panels `02+` in the same room/scene. Generating within the same active chat thread allows `gemini-nano-banana-2.1` to condition directly on the previous image output. If opening a fresh tab, attach the previous panel (`production/assets/panels/<prev_id>.jpg`) directly:

```text
Direct temporal continuation 3 seconds later from the exact previous generated panel in this same candlelit room. Maintain 100% identical facial geometry, hair, clothing, color palette, and lighting as the previous image. [EXACT CAMERA ANGLE: e.g., tight over-the-shoulder close-up / low-angle reaction shot / medium two-shot]. [EXACT ACTION, GESTURE, EXPRESSION, AND PROP FROM NARRATION BEAT]. Keep character faces and clothing 100% consistent with the attached character sheets. [APPEND GLOBAL STYLE & ERA LOCK].
```

---

## 3. Diegetic Cyan Holographic Status Window Template

Use whenever a beat has `[ON-SCREEN / QUANT LEDGER: ...]` or any system notification (replaces synthetic Pillow bottom HUD cards):

```text
[SCENE DESCRIPTION & MC POSE/EXPRESSION]. Floating diegetically in 3D perspective right in front of the MAIN CHARACTER (MC)'s hand or chest (ALWAYS in front of the MC, NEVER in front of side/background characters) is a translucent glowing cyan-blue holographic system status window with neon cyan luminous edges, subtle gold corner filigree, faint drifting blue mana motes, and crisp readable glowing white/cyan text displaying: "[EXACT SHORT TITLE AND 2-3 KEY STATS/NUMBERS]". Authentic Korean webtoon system interface seamlessly integrated into the scene lighting. [APPEND GLOBAL STYLE & ERA LOCK].
```

---

## 4. Multi-Tier Vertical Webtoon Strip Template

Use for brisk multi-beat moments (walking + smirk + reaction, or action + reaction + prop):

```text
Vertical Korean webtoon / manhwa comic strip page composed of 3 stacked rectangular panels separated by clean crisp white/black comic gutters:
- Top panel: [WIDE/MEDIUM ACTION SHOT — e.g., protagonist walking forward with floating translucent cyan holographic status window beside him].
- Middle panel: [TIGHT CLOSE-UP REACTION — e.g., sharp confident smirk with tiny expressive comic thought/SFX accent].
- Bottom panel: [DYNAMIC MOVEMENT / PROP SHOT — e.g., stepping forward down the path or tapping the ledger].
Keep character face and outfit 100% identical across all three panels. [APPEND GLOBAL STYLE & ERA LOCK].
```

---

## 5. High-Contrast Launch Thumbnail (`16:9`, `production/assets/thumbnails/`)

```text
Ultra-high-contrast Korean webtoon / manhwa YouTube thumbnail (16:9 widescreen). Split dynamic composition: foreground left features [PROTAGONIST] with glowing gold eyes and calm ruthless smirk holding [KEY PROP] beside a glowing cyan holographic crash chart; background right shows [RIVAL / COLLAPSING RED DUNGEON GATE / FALLING S-RANK BANNER] in dramatic crimson-and-gold rim lighting. Bold readable silhouette at small mobile size, rich painterly cel-shading, ZERO small cluttered text, ZERO watermarks.
```

---

## Mandatory Visual QA Checklist (Spot-Check via `read_file`)

Before accepting a batch of panels, verify:
- [ ] **Era/Setting Lock**: Zero modern clothes, glasses, monitors, or out-of-place architecture.
- [ ] **Character Consistency**: Hair, face, scars, and outfit match `assets/characters/*.png`.
- [ ] **Room Flow Match**: The drawn gesture/prop/expression literally matches the spoken lines for that panel ID.
- [ ] **Diegetic HUD Legibility**: Any floating cyan holographic window is clean, 3D-tilted in-scene, and free of mangled gibberish.
