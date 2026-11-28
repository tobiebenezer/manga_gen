---
name: aistudio-script-to-audio
description: Generate or ingest voice-over chunks, preserve a consistent narrator, normalize the audio, and measure part durations for a narrated webtoon.
---

# Script to Audio

Read the ordered chunks in `production/production_manifest.json`. Use the plain text for general speech engines. Only use tagged variants with providers that support the chosen expression tags. Select the narrator and delivery from the series bible. Keep a record of the engine, model, voice, rate and any acting direction with the project.

- For an offline audition use FFmpeg with the flite filter through `scripts/pipeline.py audio STORY --mode local-preview` from the pipeline root. Its synthetic English voice is suitable for timing tests.
- For recorded or AI Studio narration, import a WAV, MP3 or M4A per chunk into `production/audio/raw_wav/<chunk_id>.<ext>`, then run `audio STORY --mode assemble-wavs`. Match each download to its actual chunk. Check progress with [check_audio_progress.py](scripts/check_audio_progress.py).
- For Edge speech install edge-tts and choose `--mode edge-tts --voice VOICE`. For an authorized Gemini API run install google-genai, set GEMINI_API_KEY in the execution environment, and supply the available model and voice with `--model MODEL --voice VOICE`. Availability depends on the environment and account. Keep the chosen production voice when recovering from provider errors.
- The assembler normalizes chunks toward −14 LUFS and writes part audio under `production/audio/parts`. The part duration is measured. Timing within a multi-paragraph chunk is proportional to word counts. Listen and adjust consequential reveal times before rendering.
- Reuse completed chunks for the same text and voice. Use `--overwrite` and replace stale imported audio after changes. Keep missing or failed chunks pending.
