---
name: manhwa-recap-storyboard-v3
description: Convert long-form manhwa, webtoon, or webnovel recap narration scripts into full-coverage paced shot lists, timed multi-panel layouts, stable asset IDs, and consistent image-generation prompts and batches. Use for episodic recap production and continuing a series from its bible and reference art.
---

# Manhwa Recap Storyboard v3

Turn narration into an edit-ready shot plan. Use reference-video audits as a separate calibration step. Treat the pacing defaults below as production choices until source footage is measured.

## Timeline and pacing

- Read the entire supplied script and split by chapter, scene, action, decision, reveal or reaction. Use timestamps or align to audio when available. Label script-only timings as estimates and record the assumed reading rate.
- Before setting image counts, build a timing budget for each marked section. Count spoken words only. Reserve time for deliberate silence and standalone audio cues, and allow effects under speech to overlap. Record the slot length, reserved time, assumed delivery rate and timing basis (audio-aligned, script target or estimate). Compute required wpm as 60 × words / available speech seconds. If the budget is infeasible or exceeds the intended pace, give the word budget at the target runtime and the duration at the intended rate. Preserve the script and its targets unless a rewrite or retime is requested. Keep planning provisionally and align cues to the final voice-over.
- Use integer milliseconds and half-open intervals. Verify that the first start is zero, each end exceeds its start, each subsequent start equals the previous end, and the final end equals the audio duration or estimated duration. Derive holds from the boundaries.
- Start with 6–10 seconds per composition in the first 30 seconds, roughly 3–4 seconds per sequential hook panel, 6–12 seconds for action and system reveals, and 12–22 seconds for dialogue, negotiation or logistics. Adjust to the spoken phrase, reading time and narrative density. Reuse a relevant prior cliffhanger for a recap bridge.
- Preserve explicit script cues. Map PANEL or SCENE to composition instructions at the corresponding beat. Route ON-SCREEN cues into timed overlays and MOTION cues into edit keyframes. Preserve SFX, BGM shifts and silence as audio_cues with a type, cue, spoken or scene trigger, and timing or planned duration. Distinguish sound under speech from a dedicated pause. Keep music continuous across cuts when called for.
- Record the narration trigger and a visual intent for every beat. Name the visible detail that conveys the claim or action. Time reveals to the relevant phrase and use reaction shots when the character's realization is the point.

## Reveal timing

For each deduction, twist or system result, identify the clue, the evidence that establishes the answer, and the reaction. Record the exact spoken trigger for each consequential reveal, the detail to withhold until that phrase, and the edit that exposes it. Check earlier backgrounds, insets, overlays and visible portions of a collage for accidental spoilers. Preserve a deliberate flash-forward and track how much it actually discloses. Use phrase anchors until timed narration is available, then bind them to episode milliseconds.

For a comparison, reveal each value as it is spoken. Keep the first visible when the second arrives if the viewer needs both. Give labels, figures and exact lettering to the editor as separate layers.

## Style and continuity

Apply the active style lock to both prompts and generated art, including identity sheets, location sheets, inserts and revisions. Use the current user's art direction first, then a deliberately chosen project override, then the default below. When resuming a series whose bible inherited the former semi-realistic default, update its style lock and replace incompatible rendering references before generating the next batch. Preserve character identity and story continuity across the redraw.

`[STYLE_LOCK]: Flat-color 2D Korean drama webtoon, 16:9 landscape. Draw faces with fine dark contours, clearly shaped brows, simplified noses and matte skin. Group hair into solid inked shapes. Use broad color fills, one or two restrained cel-shadow shapes and softly lit, precisely drawn backgrounds. Convey emotion through eye direction, posture and small changes of expression. Use straight inked panel borders where the layout calls for them. Full-bleed rectangular art, free of lettering, speech bubbles, UI and watermarks. Exclude photographic textures, lens blur, glossy 3D skin and cinematic rim glow.`

Use the project’s supplied hall, detail-inset and reaction-strip references when available. Select the example relevant to the shot and pass it as a style/layout reference when the generator accepts image inputs. Keep character identity references separately labeled. Ignore viewer icons, black margins and rounded screenshot corners. Adapt the palette and setting to the script: ivory and antique gold suit the wedding venue; cool steel grays suit a loading dock.

Review the first character sheet and a representative scene against the selected example before expanding a batch. Check face shading, hair shapes, contour weight and the readability of the focal action at thumbnail size. If the drawing reads like a photograph or glossy render, correct that frame before using it as a reference.

- Build or ingest Batch 0 master anchors for a new series. Use neutral-background solo character sheets named anchor_<character>_T0.png and character-free location sheets named anchor_loc_<location>.png. Approve or identify usable anchors before relying on them.
- Reuse the original identity anchor across wardrobe changes. Add a wardrobe sheet when a distinct costume warrants it. Track weather, dirt, injury and temporary outfit conditions as scene state. Describe recurring locations with 3–5 tokens for architecture, palette and atmosphere, then adjust lighting when the script changes the time, weather or mood.
- Use 2–3 labeled references as a starting cap within the generator's supported limits. Specify which reference controls identity, outfit or geography. Direct the model to use those traits and follow the new shot's expression, action and camera. Avoid multi-hop chains of scene frames. Use a prior scene reference when a deliberate match or continuity edit requires its composition.
- Assign recurring story props a stable prop_id and anchor image or design description. Record persistent features, physical state, location or holder, and details already disclosed to the viewer after each relevant appearance. Use the same design for a new angle or changed physical state.
- When a panel instruction, narration and existing continuity disagree, identify the conflict, choose a provisional interpretation consistent with the spoken action and established design, and record the choice in the bible for review.
- Specify aspect ratio, shot size, perspective, character placement, sightlines, focal action, prop state, lighting and overlay-safe space. Keep surfaces blank and add exact lettering, UI values and captions in post.

## Layout and animation

| Layout | Use |
|---|---|
| SINGLE | Full-bleed establishing shot, reaction, reveal or cliffhanger |
| 2SPLIT | Action and reaction, or cause and effect, using a clear gutter and intentional split |
| 3STRIP | Three sequential actions or perspectives |
| 4GRID | Montage, itemized sequence or backstory |
| INSET | Place a small, straight-bordered detail panel in quiet space within the group shot. Keep faces and the focal gesture visible. |

For a delayed reaction, use a horizontal 2SPLIT: give the upper panel room for the exchange and the narrow lower strip to the listener’s eyes. Reveal the strip on the reaction phrase. Use a single full-width frame when the room itself carries the beat.

Before commissioning a new panel, name the new evidence, reaction, decision or spatial change that needs showing. Hold the current composition when it still carries the narration. Prefer a crop, mask or timed overlay when existing art contains the necessary detail. Keep these edits attached to their source asset. Let narrative purpose override layout targets.

Aim for a mix of layouts. A starting mix is 20–30% SINGLE and at most two consecutive beats with the same geometry. Prioritize readability and deliberate continuity. Give each new panel a meaningful change of angle, distance, action or focal detail. Keep props, sightlines and positions consistent across panels. Favor readable silhouettes and simple hand actions.

For each panel give its position, intent and reveal interval. Specify simultaneous visibility or a mask, crop or cut for sequential reveals. Record times in episode milliseconds and verify they fit the beat. Generate panels separately and composite them where distinct poses, props or accurate geometry require tighter control. Keep motion and transitions in edit notes.

## Batches and deliverables

- Plan the full chapter before generating. Work in manageable generation batches based on current tool capacity, counting individually generated panels and revisions. A chapter can span multiple batches. Provide prompts alone when requested and distinguish planned, generated and reviewed assets.
- Use stable names such as EP01_A0042_market-reaction.png. Store times in the manifest. Optionally provide timecoded NLE export aliases with an episode-wide padded sequence and HHMMSSmmm boundaries. Keep the source asset ID stable when retiming.
- Deliver batch_XX_manifest.json for production work. Include every planned timeline appearance in scope, including reuses. For each appearance include beat_id, chapter, start_ms, end_ms, hold_ms, asset_id, image_filename, source_mode (NEW or REUSE), status, layout_type, narration_trigger, visual_intent, panel cues, transition, motion_plan, overlay_cues and reference_anchors. Give each overlay text, in_ms and out_ms. Include section timing budgets and timing basis. For relevant beats add reveal_cues (trigger_phrase, withheld_detail, reveal_method), prop_ids and audio_cues. Supply generation prompts for new assets.
- Track editable panel sources, finished composites and continuity references as different asset types. Report distinct generated source images, unique finished story compositions and timeline appearances separately. Label planned quantities and list reference sheets separately from story art. Count a crop or pan of an existing image as reuse.
- Deliver a portable series_bible.json with series_style_lock, characters, wardrobe tiers, locations, anchor filenames, relative asset paths, prop records, continuity decisions, current continuity state and progress through chapters and batches. For cross-chat handoff, include the referenced images alongside the bible when available and mark missing files.
- Before delivery, verify coverage, narration timing, asset references, continuity, and overlay and panel bounds. Flag timing estimates and images still pending.

## Playback review

Review consequential reveals at normal speed. For an evidence-led scene, check whether a first-time viewer can identify the clue, the proof and the reason for the reaction in order. Review overlays at phone viewing size with captions present when applicable. Check legibility, contrast, occlusion and enough reading time before the next cue. Split a dense overlay across spoken phrases and hold the final comparison. If only a script or prompt plan exists, report these playback checks as pending and describe the specific scene to test.

## Prompt pack handoff

Own script-to-prompt decisions in Manhwa Recap Storyboard v3. For prompt-only work, deliver the storyboard, series bible and reusable prompt pack and stop before image generation. When the user asks for images too, pass the same pack directly to aistudio-manhwa-image-gen. Keep their existing flat-color style lock, visual samples and reveal rules in effect.

Write one per-part pack to `production/prompts/pNN.json`. Include an `assets` array with one entry per distinct generation job. Each entry has a stable `asset_id`, an `output` path relative to production, a complete standalone `prompt` with the active style lock, and ordered `references` containing `path` (relative to production) and `role` (identity, style, prop or location). Stage referenced images under the declared paths for a portable handoff. Include any new master sheets as jobs before the panels that use them. Use `assets/characters/` for character sheets and `assets/panels/` for finished story frames. In the edit, map every appearance to the same asset ID and basename as its finished frame. Reuse established jobs across beats and parts. Keep lettering, exact HUD values, narration timings and mask events in the edit. A shared asset repeated in two packs must have identical prompt, output and references.

Use the [prompt templates](references/prompt-templates.md) when composing the pack.
