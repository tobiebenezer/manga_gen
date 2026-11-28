#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "edge-tts>=7.0.0",
#   "google-genai>=1.0.0",
# ]
# ///
"""
Multi-backend TTS generator & audio timing locker for youtube-video-compiler.
Modes:
  - assemble-wavs: Normalize & stitch downloaded Google AI Studio Playground WAVs (pXX_cYY.wav)
  - edge-tts:      $0 zero-key neural TTS fallback (unlimited batch)
  - gemini-api:    Official google-genai v1beta gemini-3.8-flash-tts streaming synthesis
Outputs normalized -14 LUFS MP3s per part + exact production/audio_timings.json + CHAPTER_TIMESTAMPS_FINAL.txt.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import struct
import tempfile
import subprocess
from pathlib import Path


def run_cmd(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def ffprobe_duration(path: Path) -> float:
    out = run_cmd([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ])
    return float(out)


def convert_pcm_to_wav(audio_data: bytes, mime_type: str) -> bytes:
    rate = 24000
    bits = 16
    for param in mime_type.split(";"):
        p = param.strip()
        if p.lower().startswith("rate="):
            try:
                rate = int(p.split("=", 1)[1])
            except ValueError:
                pass
        elif p.startswith("audio/L"):
            try:
                bits = int(p.split("L", 1)[1])
            except ValueError:
                pass
    num_channels = 1
    data_size = len(audio_data)
    bytes_per_sample = bits // 8
    block_align = num_channels * bytes_per_sample
    byte_rate = rate * block_align
    chunk_size = 36 + data_size
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF", chunk_size, b"WAVE", b"fmt ", 16, 1,
        num_channels, rate, byte_rate, block_align, bits, b"data", data_size,
    )
    return header + audio_data


def normalize_chunk_to_mp3(src: Path, dst: Path) -> float:
    # Trim >0.6s trailing dead silence safely, normalize speech chunk, encode clean 48kHz stereo/mono MP3
    run_cmd([
        "ffmpeg", "-y", "-v", "error", "-i", str(src),
        "-af", "silenceremove=start_periods=1:start_silence=0.15:start_threshold=-48dB,areverse,silenceremove=start_periods=1:start_silence=0.25:start_threshold=-48dB,areverse,loudnorm=I=-14:TP=-1.5:LRA=11",
        "-ar", "48000", "-ac", "2", "-b:a", "128k",
        str(dst),
    ])
    return ffprobe_duration(dst)


async def synth_edge_tts(text: str, out_mp3: Path, voice: str, rate: str) -> None:
    import edge_tts
    communicate = edge_tts.Communicate(text, voice=voice, rate=rate)
    await communicate.save(str(out_mp3))


def synth_gemini_api(text: str, out_wav: Path, model: str, voice: str, style_prompt: str, temperature: float) -> None:
    from google import genai
    from google.genai import types

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is required for --mode gemini-api")
    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(api_version="v1beta"))
    prompt = f"{style_prompt}\n\n## Transcript:\n{text}" if style_prompt else f"## Transcript:\n{text}"
    contents = [types.Content(role="user", parts=[types.Part.from_text(text=prompt)])]
    cfg = types.GenerateContentConfig(
        temperature=temperature,
        response_modalities=["audio"],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)
            )
        ),
    )
    audio_data = bytearray()
    mime_type = "audio/L16;rate=24000"
    for chunk in client.models.generate_content_stream(model=model, contents=contents, config=cfg):
        if chunk.parts and chunk.parts[0].inline_data and chunk.parts[0].inline_data.data:
            inline = chunk.parts[0].inline_data
            audio_data.extend(inline.data)
            if inline.mime_type:
                mime_type = inline.mime_type
    if not audio_data:
        raise RuntimeError(f"Gemini TTS returned empty audio for {out_wav.name}")
    out_wav.write_bytes(convert_pcm_to_wav(bytes(audio_data), mime_type))


def fmt_ts(seconds: float) -> str:
    sec = int(round(seconds))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}"


def stitch_unit(unit: dict, norm_dir: Path, parts_out_dir: Path, gap_sec: float = 0.35) -> dict:
    # Build gap silence file once
    gap_file = norm_dir / "_gap.mp3"
    if not gap_file.exists():
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo",
            "-t", str(gap_sec), "-b:a", "128k", str(gap_file),
        ])

    concat_list = norm_dir / f"_{unit['part_id']}_concat.txt"
    entries = []
    chunk_timings = []
    cursor = 0.0

    for idx, ch in enumerate(unit["chunks"]):
        mp3_path = norm_dir / f"{ch['chunk_id']}.mp3"
        if not mp3_path.exists():
            raise FileNotFoundError(f"Missing normalized chunk audio: {mp3_path}")
        dur = ffprobe_duration(mp3_path)
        chunk_timings.append({
            "chunk_id": ch["chunk_id"],
            "start": round(cursor, 3),
            "end": round(cursor + dur, 3),
            "duration": round(dur, 3),
            "words": ch["words"],
            "segment_ids": ch["segment_ids"],
        })
        entries.append(f"file '{mp3_path.resolve()}'")
        cursor += dur
        if idx < len(unit["chunks"]) - 1:
            entries.append(f"file '{gap_file.resolve()}'")
            cursor += gap_sec

    concat_list.write_text("\n".join(entries) + "\n", encoding="utf-8")
    part_mp3 = parts_out_dir / f"{unit['part_id']}.mp3"
    run_cmd([
        "ffmpeg", "-y", "-v", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_list),
        "-c:a", "libmp3lame", "-ar", "48000", "-ac", "2", "-b:a", "128k",
        str(part_mp3),
    ])
    actual_dur = ffprobe_duration(part_mp3)

    # Distribute segment timings proportionally by word weight inside each measured chunk
    seg_lookup = {s["seg_id"]: s for s in unit["segments"]}
    segment_timings = []
    for ct in chunk_timings:
        segs = [seg_lookup[sid] for sid in ct["segment_ids"]]
        total_w = max(1, sum(max(1, s["words"]) for s in segs))
        scur = ct["start"]
        for s in segs:
            sdur = ct["duration"] * (max(1, s["words"]) / total_w)
            segment_timings.append({
                "seg_id": s["seg_id"],
                "start": round(scur, 3),
                "end": round(scur + sdur, 3),
                "duration": round(sdur, 3),
                "panel_id": s["panel_id"],
                "hud_id": s["hud_id"],
                "bgm": s["bgm"],
                "ambience": s["ambience"],
                "sfx": s["sfx"],
                "motion": s["motion"],
                "pause_before_sec": s["pause_before_sec"],
            })
            scur += sdur

    # Hold the preceding visual through inter-chunk silence and the encoded tail.
    for i, segment in enumerate(segment_timings):
        end = segment_timings[i + 1]["start"] if i + 1 < len(segment_timings) else round(actual_dur, 3)
        segment["end"] = end
        segment["duration"] = round(end - segment["start"], 3)
    return {
        "timing_basis": "measured part duration; word-weighted segment estimates within measured chunks",
        "part_id": unit["part_id"],
        "title": unit["title"],
        "audio_file": str(part_mp3),
        "duration": round(actual_dur, 3),
        "words": unit["total_words"],
        "effective_wpm": round((unit["total_words"] / actual_dur) * 60, 1) if actual_dur > 0 else 0,
        "chunks": chunk_timings,
        "segments": segment_timings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize/assemble narration audio and compute exact timings.")
    parser.add_argument("story_dir", type=Path)
    parser.add_argument("--mode", choices=["assemble-wavs", "edge-tts", "gemini-api", "local-preview"], required=True)
    parser.add_argument("--voice", default=None, help="Voice name (e.g. Enzo for Gemini, en-US-ChristopherNeural for edge-tts)")
    parser.add_argument("--rate", default="+4%", help="Speaking rate adjustment for edge-tts")
    parser.add_argument("--model", default="gemini-3.8-flash-tts", help="Gemini TTS model ID")
    parser.add_argument("--style", default="Read clearly with measured pacing and natural pauses.", help="Style directive for gemini-api")
    parser.add_argument("--temperature", type=float, default=0.85)
    parser.add_argument("--parts", default="all", help="Comma list of part_ids like 'p01' or 'all'")
    parser.add_argument("--include-short", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    if args.voice is None:
        args.voice = {"local-preview": "slt", "gemini-api": "Enzo"}.get(args.mode, "en-US-ChristopherNeural")
    prod_dir = args.story_dir.resolve() / "production"
    manifest = json.loads((prod_dir / "production_manifest.json").read_text(encoding="utf-8"))
    raw_dir = prod_dir / "audio" / "raw_wav"
    norm_dir = prod_dir / "audio" / "norm_chunks"
    parts_out_dir = prod_dir / "audio" / "parts"
    raw_dir.mkdir(parents=True, exist_ok=True)
    norm_dir.mkdir(parents=True, exist_ok=True)
    parts_out_dir.mkdir(parents=True, exist_ok=True)

    wanted = None if args.parts.lower() == "all" else {t.strip() for t in args.parts.split(",") if t.strip()}
    units = [u for u in manifest["parts"] if wanted is None or u["part_id"] in wanted]
    if args.include_short and manifest.get("teaser_short"):
        units.append(manifest["teaser_short"])

    for unit in units:
        for ch in unit["chunks"]:
            cid = ch["chunk_id"]
            norm_mp3 = norm_dir / f"{cid}.mp3"
            if norm_mp3.exists() and not args.overwrite:
                continue
            if args.mode == "assemble-wavs":
                candidates = [raw_dir / f"{cid}.wav", raw_dir / f"{cid}.mp3", raw_dir / f"{cid}.m4a"]
                src = next((c for c in candidates if c.exists()), None)
                if src is None:
                    raise FileNotFoundError(f"Expected downloaded AI Studio file at {raw_dir / (cid + '.wav')}")
                normalize_chunk_to_mp3(src, norm_mp3)
            elif args.mode == "local-preview":
                # Keep user narration out of FFmpeg filter expressions and shell commands.
                if args.voice not in {"slt", "kal", "kal16", "awb", "rms"}:
                    parser.error("Unsupported flite voice")
                with tempfile.TemporaryDirectory() as tmp:
                    Path(tmp, "speech.txt").write_text(ch["text_plain"], encoding="utf-8")
                    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                                    f"flite=textfile=speech.txt:voice={args.voice}", "speech.wav"],
                                   cwd=tmp, check=True)
                    normalize_chunk_to_mp3(Path(tmp, "speech.wav"), norm_mp3)
            elif args.mode == "edge-tts":
                raw_mp3 = raw_dir / f"{cid}_edge.mp3"
                asyncio.run(synth_edge_tts(ch["text_plain"], raw_mp3, args.voice, args.rate))
                normalize_chunk_to_mp3(raw_mp3, norm_mp3)
                raw_mp3.unlink(missing_ok=True)
            elif args.mode == "gemini-api":
                raw_wav = raw_dir / f"{cid}.wav"
                synth_gemini_api(ch["text_aistudio"], raw_wav, args.model, args.voice, args.style, args.temperature)
                normalize_chunk_to_mp3(raw_wav, norm_mp3)

    timings_path = prod_dir / "audio_timings.json"
    existing = json.loads(timings_path.read_text(encoding="utf-8")) if timings_path.exists() else {"units": {}}

    for unit in units:
        existing["units"][unit["part_id"]] = stitch_unit(unit, norm_dir, parts_out_dir)

    timings_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")

    # Emit calibrated YouTube chapter timestamps for compiled feature parts
    ts_lines = []
    cur = 0.0
    for p in manifest["parts"]:
        u = existing["units"].get(p["part_id"])
        if not u:
            continue
        ts_lines.append(f"{fmt_ts(cur)} {u['title']}")
        cur += u["duration"]
    if ts_lines:
        (prod_dir / "CHAPTER_TIMESTAMPS_FINAL.txt").write_text("\n".join(ts_lines) + "\n", encoding="utf-8")

    print(json.dumps({
        "status": "ok",
        "mode": args.mode,
        "processed_units": [
            {"part_id": u["part_id"], "duration_sec": existing["units"][u["part_id"]]["duration"], "wpm": existing["units"][u["part_id"]]["effective_wpm"]}
            for u in units
        ],
    }, indent=2))


if __name__ == "__main__":
    main()
