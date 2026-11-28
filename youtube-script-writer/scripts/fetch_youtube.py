#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "yt-dlp>=2025.1.0",
#   "youtube-transcript-api>=1.0.0",
# ]
# ///
"""Fetch YouTube video/channel metadata, transcripts, and quantitative style telemetry.

Designed for the `youtube-script-writer` Antigravity skill.
Supports single videos (including Shorts and &t= timestamps), channels (including
URL-encoded Unicode handles like @%E6%9D%8E%E5%BD%B0%E7%92%8B), dual-engine
transcript extraction, full-transcript telemetry, and bounded 4-window sampling
for ultra-long videos (>20 minutes).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
WORD_RE = re.compile(r"[A-Za-z0-9']+|\w+", re.UNICODE)
TIMESTAMP_LINE_RE = re.compile(
    r"(?:^|\n)\s*(\d{1,2}:\d{2}(?::\d{2})?)\s*[-–—|]?\s*([^\n]{2,120})"
)

FIRST_PERSON = {"i", "me", "my", "mine", "myself", "i'm", "i've", "i'll", "i'd"}
SECOND_PERSON = {"you", "your", "yours", "yourself", "you're", "you've", "you'll", "you'd"}
THIRD_PERSON = {
    "he", "him", "his", "himself", "he's", "he'd", "he'll",
    "she", "her", "hers", "herself", "she's", "she'd", "she'll",
    "they", "them", "their", "theirs", "themselves", "they're",
}


class FetchError(Exception):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


def parse_timestamp_param(raw: str | None) -> int | None:
    """Parse YouTube &t= parameter values like '38s', '1m20s', '1h2m3s', or '90'."""
    if not raw:
        return None
    s = raw.strip().lower()
    if s.isdigit():
        return int(s)
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", s)
    if not m or not any(m.groups()):
        return None
    hours = int(m.group(1) or 0)
    mins = int(m.group(2) or 0)
    secs = int(m.group(3) or 0)
    return hours * 3600 + mins * 60 + secs


def format_hms(seconds: float | int | None) -> str:
    if seconds is None:
        return "0:00"
    total = max(0, int(round(seconds)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def make_channel_slug(
    channel_name: str | None = None,
    handle: str | None = None,
    channel_id: str | None = None,
) -> str:
    """Produce a clean ASCII kebab-case slug, preferring channel display name."""
    candidates = [channel_name, handle.lstrip("@") if handle else None, channel_id]
    for cand in candidates:
        if not cand:
            continue
        decoded = unquote(cand).strip()
        ascii_text = (
            unicodedata.normalize("NFKD", decoded)
            .encode("ascii", "ignore")
            .decode("ascii")
            .lower()
        )
        slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
        if len(slug) >= 2:
            return slug[:64]
    seed = (channel_name or handle or channel_id or "channel").encode("utf-8")
    return f"channel-{hashlib.sha1(seed).hexdigest()[:8]}"


def parse_youtube_target(raw_input: str, mode_override: str = "auto", format_override: str = "auto") -> dict[str, Any]:
    """Classify a YouTube video URL, channel URL/handle, or video ID."""
    target = raw_input.strip()
    if not target:
        raise FetchError("INVALID_URL", "Empty URL or video ID.")

    # Bare 11-char video ID
    if VIDEO_ID_RE.match(target):
        return {
            "mode": "video" if mode_override == "auto" else mode_override,
            "format": format_override,
            "video_id": target,
            "normalized_url": f"https://www.youtube.com/watch?v={target}",
            "focus_start_seconds": None,
            "handle": None,
        }

    # Bare @handle
    if target.startswith("@"):
        target = f"https://www.youtube.com/{target}"
    elif not re.match(r"^https?://", target, re.I):
        if "youtube.com" in target or "youtu.be" in target:
            target = f"https://{target}"
        else:
            raise FetchError("INVALID_URL", f"Not a recognized YouTube URL, @handle, or video ID: {raw_input}")

    parsed = urlparse(target)
    host = parsed.netloc.lower().lstrip("www.").lstrip("m.")
    if host not in {"youtube.com", "youtu.be", "music.youtube.com"}:
        raise FetchError("INVALID_URL", f"Unsupported host '{parsed.netloc}'. Expected youtube.com or youtu.be.")

    qs = parse_qs(parsed.query)
    focus_sec = parse_timestamp_param((qs.get("t") or qs.get("start") or [None])[0])
    path_parts = [p for p in parsed.path.split("/") if p]

    # youtu.be/<id>
    if host == "youtu.be":
        if not path_parts or not VIDEO_ID_RE.match(path_parts[0]):
            raise FetchError("INVALID_URL", f"Could not extract video ID from {raw_input}")
        vid = path_parts[0]
        return {
            "mode": "video" if mode_override == "auto" else mode_override,
            "format": format_override,
            "video_id": vid,
            "normalized_url": f"https://www.youtube.com/watch?v={vid}",
            "focus_start_seconds": focus_sec,
            "handle": None,
        }

    # youtube.com/watch?v=<id>
    if path_parts and path_parts[0] == "watch":
        vid = (qs.get("v") or [None])[0]
        if not vid or not VIDEO_ID_RE.match(vid):
            raise FetchError("INVALID_URL", f"Missing or invalid 'v' parameter in {raw_input}")
        return {
            "mode": "video" if mode_override == "auto" else mode_override,
            "format": format_override,
            "video_id": vid,
            "normalized_url": f"https://www.youtube.com/watch?v={vid}",
            "focus_start_seconds": focus_sec,
            "handle": None,
        }

    # youtube.com/shorts/<id> or /embed/<id> or /live/<id>
    if len(path_parts) >= 2 and path_parts[0] in {"shorts", "embed", "live"}:
        vid = path_parts[1]
        if not VIDEO_ID_RE.match(vid):
            raise FetchError("INVALID_URL", f"Invalid video ID '{vid}' in {raw_input}")
        detected_fmt = "shorts" if path_parts[0] == "shorts" else "auto"
        return {
            "mode": "video" if mode_override == "auto" else mode_override,
            "format": detected_fmt if format_override == "auto" else format_override,
            "video_id": vid,
            "normalized_url": f"https://www.youtube.com/watch?v={vid}",
            "focus_start_seconds": focus_sec,
            "handle": None,
        }

    # Channel URLs: /@handle, /channel/UC..., /c/..., /user/...
    if path_parts and (
        path_parts[0].startswith("@")
        or path_parts[0] in {"channel", "c", "user"}
    ):
        if path_parts[0].startswith("@"):
            base_path = f"/{path_parts[0]}"
            handle = unquote(path_parts[0])
            tab = path_parts[1].lower() if len(path_parts) >= 2 else None
        else:
            if len(path_parts) < 2:
                raise FetchError("INVALID_URL", f"Incomplete channel URL: {raw_input}")
            base_path = f"/{path_parts[0]}/{path_parts[1]}"
            handle = unquote(path_parts[1])
            tab = path_parts[2].lower() if len(path_parts) >= 3 else None

        detected_fmt = "shorts" if tab == "shorts" else ("long" if tab == "videos" else "auto")
        eff_fmt = detected_fmt if format_override == "auto" else format_override
        tab_suffix = "/shorts" if eff_fmt == "shorts" else "/videos"
        return {
            "mode": "channel" if mode_override == "auto" else mode_override,
            "format": eff_fmt,
            "video_id": None,
            "normalized_url": f"https://www.youtube.com{base_path}{tab_suffix}",
            "channel_base_url": f"https://www.youtube.com{base_path}",
            "focus_start_seconds": None,
            "handle": handle,
        }

    raise FetchError("INVALID_URL", f"Could not classify YouTube URL: {raw_input}")


def clean_caption_text(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("\n", " ").replace("\r", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_vtt_content(vtt_text: str) -> list[dict[str, Any]]:
    """Parse WebVTT subtitles into deduplicated timestamped segments."""
    segments: list[dict[str, Any]] = []
    ts_re = re.compile(
        r"(?:(\d{2}):)?(\d{2}):(\d{2})\.(\d{3})\s*-->\s*(?:(\d{2}):)?(\d{2}):(\d{2})\.(\d{3})"
    )
    lines = vtt_text.splitlines()
    i = 0
    prev_text = ""
    while i < len(lines):
        m = ts_re.search(lines[i])
        if m:
            sh, sm, ss, sms = int(m.group(1) or 0), int(m.group(2)), int(m.group(3)), int(m.group(4))
            eh, em, es, ems = int(m.group(5) or 0), int(m.group(6)), int(m.group(7)), int(m.group(8))
            start = sh * 3600 + sm * 60 + ss + sms / 1000.0
            end = eh * 3600 + em * 60 + es + ems / 1000.0
            i += 1
            buf = []
            while i < len(lines) and lines[i].strip():
                buf.append(lines[i])
                i += 1
            cleaned = clean_caption_text(" ".join(buf))
            if cleaned and cleaned != prev_text:
                # Handle rolling auto-caption lines where new cue starts with previous cue
                if prev_text and cleaned.startswith(prev_text) and len(cleaned) > len(prev_text):
                    delta = cleaned[len(prev_text):].strip()
                    if delta:
                        segments.append({"start": start, "duration": max(0.1, end - start), "text": delta})
                else:
                    segments.append({"start": start, "duration": max(0.1, end - start), "text": cleaned})
                prev_text = cleaned
        else:
            i += 1
    return segments


def parse_json3_content(raw_json: str) -> list[dict[str, Any]]:
    """Parse YouTube json3 subtitle payload into timestamped segments."""
    data = json.loads(raw_json)
    segments: list[dict[str, Any]] = []
    for ev in data.get("events", []):
        segs = ev.get("segs")
        if not segs:
            continue
        text = clean_caption_text("".join(s.get("utf8", "") for s in segs))
        if not text:
            continue
        start = float(ev.get("tStartMs", 0)) / 1000.0
        dur = float(ev.get("dDurationMs", 0)) / 1000.0
        segments.append({"start": start, "duration": max(0.1, dur), "text": text})
    return segments


def extract_description_chapters(description: str | None) -> list[dict[str, Any]]:
    """Extract timestamped chapters from a video description if YouTube chapters are absent."""
    if not description:
        return []
    chapters: list[dict[str, Any]] = []
    for m in TIMESTAMP_LINE_RE.finditer(description):
        ts_str, label = m.group(1), m.group(2).strip()
        parts = [int(p) for p in ts_str.split(":")]
        sec = parts[0] * 3600 + parts[1] * 60 + parts[2] if len(parts) == 3 else parts[0] * 60 + parts[1]
        chapters.append({"start_time": sec, "timestamp": ts_str, "title": label})
    return chapters[:60]


def compute_telemetry(segments: list[dict[str, Any]], duration_seconds: float | None, is_short_url: bool = False) -> dict[str, Any]:
    """Compute quantitative speech, pacing, and POV telemetry across the entire transcript."""
    full_text = " ".join(s["text"] for s in segments if s.get("text"))
    words = WORD_RE.findall(full_text)
    total_words = len(words)

    last_end = 0.0
    if segments:
        last = segments[-1]
        last_end = float(last["start"]) + float(last.get("duration", 0))
    eff_duration = float(duration_seconds) if duration_seconds and duration_seconds > 0 else last_end
    minutes = eff_duration / 60.0 if eff_duration > 0 else 0.0
    estimated_wpm = round(total_words / minutes, 1) if minutes > 0 else 0.0

    # Punctuation check (auto-captions often omit sentence punctuation)
    sentence_punct_count = len(re.findall(r"[.!?]", full_text))
    punctuated = sentence_punct_count >= max(3, int(total_words / 80))
    if punctuated:
        sentences = [s.strip() for s in re.split(r"[.!?]+", full_text) if len(WORD_RE.findall(s)) >= 2]
        avg_sentence_words = round(sum(len(WORD_RE.findall(s)) for s in sentences) / max(1, len(sentences)), 1)
        question_count = full_text.count("?")
        questions_per_min = round(question_count / max(0.1, minutes), 2)
    else:
        avg_sentence_words = None
        question_count = 0
        questions_per_min = None

    # Pronoun profile to detect 1st-person vs 2nd-person vs 3rd-person narration
    lower_words = [w.lower() for w in words]
    fp = sum(1 for w in lower_words if w in FIRST_PERSON)
    sp = sum(1 for w in lower_words if w in SECOND_PERSON)
    tp = sum(1 for w in lower_words if w in THIRD_PERSON)
    ptotal = max(1, fp + sp + tp)
    pov_ratios = {
        "first_person_pct": round(100.0 * fp / ptotal, 1),
        "second_person_pct": round(100.0 * sp / ptotal, 1),
        "third_person_pct": round(100.0 * tp / ptotal, 1),
    }
    if pov_ratios["third_person_pct"] >= 50:
        dominant_pov = "third-person narration (he/she/they)"
    elif pov_ratios["first_person_pct"] >= 45:
        dominant_pov = "first-person narration (I/my)"
    elif pov_ratios["second_person_pct"] >= 35:
        dominant_pov = "direct-to-viewer (you/your)"
    else:
        dominant_pov = "mixed POV"

    # Format classification
    if is_short_url or (0 < eff_duration <= 65):
        detected_format = "shorts"
    elif eff_duration > 1200:
        detected_format = "ultra_long"
    else:
        detected_format = "long_form"

    # Exact opening hook text (first 15s for Shorts, first 45s for long/ultra-long)
    hook_cutoff = 15.0 if detected_format == "shorts" else 45.0
    hook_text = " ".join(s["text"] for s in segments if float(s["start"]) <= hook_cutoff).strip()

    return {
        "duration_seconds": int(round(eff_duration)),
        "duration_hms": format_hms(eff_duration),
        "detected_format": detected_format,
        "total_words": total_words,
        "estimated_wpm": estimated_wpm,
        "punctuated": punctuated,
        "avg_sentence_words": avg_sentence_words,
        "question_count": question_count,
        "questions_per_min": questions_per_min,
        "pronoun_profile": pov_ratios,
        "dominant_pov": dominant_pov,
        "opening_hook_seconds": int(hook_cutoff),
        "opening_hook_excerpt": hook_text[:1200],
    }


def group_segments_into_blocks(
    segments: list[dict[str, Any]],
    block_seconds: int = 30,
    max_words: int | None = None,
) -> list[dict[str, Any]]:
    """Group caption segments into readable timestamped blocks, optionally capped by word count."""
    if not segments:
        return []
    blocks: list[dict[str, Any]] = []
    cur_start = float(segments[0]["start"])
    cur_texts: list[str] = []
    total_words = 0

    for seg in segments:
        txt = seg.get("text", "").strip()
        if not txt:
            continue
        seg_start = float(seg["start"])
        seg_words = len(WORD_RE.findall(txt))

        if cur_texts and (seg_start - cur_start) >= block_seconds:
            blocks.append({
                "timestamp": format_hms(cur_start),
                "start_seconds": int(cur_start),
                "text": " ".join(cur_texts),
            })
            cur_start = seg_start
            cur_texts = []

        cur_texts.append(txt)
        total_words += seg_words
        if max_words is not None and total_words >= max_words:
            break

    if cur_texts:
        blocks.append({
            "timestamp": format_hms(cur_start),
            "start_seconds": int(cur_start),
            "text": " ".join(cur_texts),
        })
    return blocks


def slice_window(
    segments: list[dict[str, Any]],
    start_sec: float,
    max_words: int,
    block_seconds: int = 30,
) -> dict[str, Any]:
    sliced = [s for s in segments if float(s["start"]) >= max(0.0, start_sec)]
    blocks = group_segments_into_blocks(sliced, block_seconds=block_seconds, max_words=max_words)
    word_count = sum(len(WORD_RE.findall(b["text"])) for b in blocks)
    return {
        "window_start": format_hms(start_sec),
        "window_start_seconds": int(max(0.0, start_sec)),
        "word_count": word_count,
        "blocks": blocks,
    }


def build_transcript_payload(
    segments: list[dict[str, Any]],
    telemetry: dict[str, Any],
    window_mode: str = "auto",
    focus_start_seconds: int | None = None,
) -> dict[str, Any]:
    """Return either full grouped transcript (<=20 min) or bounded representative windows (>20 min)."""
    dur = telemetry["duration_seconds"]
    total_words = telemetry["total_words"]
    is_short = telemetry["detected_format"] == "shorts"
    block_sec = 5 if is_short else 30

    use_full = (
        window_mode == "full"
        or (window_mode == "auto" and dur <= 1200 and total_words <= 4000)
    )

    if use_full:
        payload: dict[str, Any] = {
            "transcript_mode": "full",
            "blocks": group_segments_into_blocks(segments, block_seconds=block_sec),
        }
        if focus_start_seconds is not None:
            payload["focus_window"] = slice_window(
                segments, max(0, focus_start_seconds - 15), max_words=500, block_seconds=block_sec
            )
        return payload

    # Sampled multi-window mode for ultra-long videos (>20 min)
    windows: dict[str, Any] = {
        "hook_window": slice_window(segments, 0, max_words=750, block_seconds=30),
        "early_arc_window": slice_window(segments, dur * 0.20, max_words=500, block_seconds=30),
        "mid_climax_window": slice_window(segments, dur * 0.50, max_words=500, block_seconds=30),
        "outro_window": slice_window(segments, max(0, dur - 240), max_words=550, block_seconds=30),
    }
    if focus_start_seconds is not None:
        windows["focus_window"] = slice_window(
            segments, max(0, focus_start_seconds - 15), max_words=550, block_seconds=30
        )
    return {
        "transcript_mode": "sampled",
        "sampled_reason": f"Video is {telemetry['duration_hms']} ({total_words} words); bounded representative windows emitted while telemetry reflects 100% of the transcript.",
        "windows": windows,
    }


def fetch_transcript_via_api(video_id: str, lang: str = "en") -> tuple[list[dict[str, Any]], dict[str, Any]] | None:
    """Primary transcript fetcher using youtube-transcript-api (v1.x and v0.x compatible)."""
    from youtube_transcript_api import YouTubeTranscriptApi

    try:
        if hasattr(YouTubeTranscriptApi, "list_transcripts"):
            tlist = YouTubeTranscriptApi.list_transcripts(video_id)
        else:
            tlist = YouTubeTranscriptApi().list(video_id)
    except Exception:
        return None

    transcripts = list(tlist)
    if not transcripts:
        return None

    lang_base = lang.lower().split("-")[0]

    def rank(t: Any) -> tuple[int, int]:
        code = (getattr(t, "language_code", "") or "").lower()
        is_gen = bool(getattr(t, "is_generated", True))
        exact = code == lang.lower()
        prefix = code.split("-")[0] == lang_base
        if exact and not is_gen:
            return (0, 0)
        if prefix and not is_gen:
            return (1, 0)
        if exact and is_gen:
            return (2, 0)
        if prefix and is_gen:
            return (3, 0)
        if not is_gen:
            return (4, 0)
        return (5, 0)

    chosen = sorted(transcripts, key=rank)[0]
    try:
        fetched = chosen.fetch()
    except Exception:
        return None

    segments: list[dict[str, Any]] = []
    for item in fetched:
        if isinstance(item, dict):
            start = float(item.get("start", 0.0))
            dur = float(item.get("duration", 0.0))
            txt = clean_caption_text(item.get("text", ""))
        else:
            start = float(getattr(item, "start", 0.0))
            dur = float(getattr(item, "duration", 0.0))
            txt = clean_caption_text(getattr(item, "text", ""))
        if txt:
            segments.append({"start": start, "duration": max(0.1, dur), "text": txt})

    if not segments:
        return None

    meta = {
        "engine": "youtube-transcript-api",
        "language_code": getattr(chosen, "language_code", lang),
        "is_generated": bool(getattr(chosen, "is_generated", True)),
        "source_type": "auto-generated" if getattr(chosen, "is_generated", True) else "manual",
    }
    return segments, meta


def fetch_transcript_via_ytdlp(video_url: str, lang: str = "en") -> tuple[list[dict[str, Any]], dict[str, Any]] | None:
    """Fallback transcript fetcher using yt-dlp subtitle download into a temp dir."""
    import yt_dlp

    lang_base = lang.lower().split("-")[0]
    with tempfile.TemporaryDirectory(prefix="yt_subs_") as tmpdir:
        outtmpl = os.path.join(tmpdir, "%(id)s.%(ext)s")
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": [lang, lang_base, f"{lang_base}.*", "en", "en.*"],
            "subtitlesformat": "json3/vtt/best",
            "outtmpl": outtmpl,
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([video_url])
        except Exception:
            return None

        files = sorted(Path(tmpdir).iterdir(), key=lambda p: (0 if p.suffix == ".json3" else 1, p.name))
        for path in files:
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
                if path.suffix == ".json3":
                    segs = parse_json3_content(content)
                elif path.suffix == ".vtt":
                    segs = parse_vtt_content(content)
                else:
                    continue
                if segs:
                    parts = path.stem.split(".")
                    detected_lang = parts[-1] if len(parts) > 1 else lang
                    return segs, {
                        "engine": "yt-dlp",
                        "language_code": detected_lang,
                        "is_generated": True,
                        "source_type": f"yt-dlp-{path.suffix.lstrip('.')}",
                    }
            except Exception:
                continue
    return None


def fetch_single_video(
    video_url: str,
    lang: str = "en",
    window_mode: str = "auto",
    focus_start_seconds: int | None = None,
    is_short_hint: bool = False,
    save_full_transcript: str | None = None,
) -> dict[str, Any]:
    """Fetch metadata, chapters, transcript, and telemetry for a single YouTube video."""
    import yt_dlp

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url, download=False)
    except Exception as exc:
        raise FetchError("FETCH_ERROR", f"yt-dlp failed to fetch metadata for {video_url}: {exc}")

    if not info:
        raise FetchError("FETCH_ERROR", f"Empty metadata returned for {video_url}")

    video_id = info.get("id")
    canonical_url = f"https://www.youtube.com/watch?v={video_id}" if video_id else video_url

    transcript_result = fetch_transcript_via_api(video_id, lang=lang) if video_id else None
    if not transcript_result:
        transcript_result = fetch_transcript_via_ytdlp(canonical_url, lang=lang)

    if not transcript_result:
        raise FetchError(
            "NO_TRANSCRIPT",
            f"No captions or auto-generated transcript available for video '{info.get('title', video_id)}'.",
            details={"video_id": video_id, "title": info.get("title")},
        )

    segments, transcript_meta = transcript_result
    duration = info.get("duration")
    telemetry = compute_telemetry(segments, duration, is_short_url=is_short_hint)
    transcript_payload = build_transcript_payload(
        segments,
        telemetry,
        window_mode=window_mode,
        focus_start_seconds=focus_start_seconds,
    )

    if save_full_transcript:
        out_path = Path(save_full_transcript)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [f"[{format_hms(s['start'])}] {s['text']}" for s in segments]
        out_path.write_text("\n".join(lines), encoding="utf-8")

    raw_chapters = info.get("chapters") or []
    chapters = [
        {
            "start_time": int(c.get("start_time", 0)),
            "timestamp": format_hms(c.get("start_time", 0)),
            "title": c.get("title", ""),
        }
        for c in raw_chapters
    ] or extract_description_chapters(info.get("description"))

    channel_name = info.get("channel") or info.get("uploader") or ""
    channel_id = info.get("channel_id") or info.get("uploader_id") or ""
    uploader_id = info.get("uploader_id") or ""

    return {
        "video_id": video_id,
        "url": canonical_url,
        "title": info.get("title", ""),
        "channel_name": channel_name,
        "channel_id": channel_id,
        "channel_handle": unquote(uploader_id) if uploader_id else "",
        "channel_slug": make_channel_slug(channel_name, uploader_id, channel_id),
        "upload_date": info.get("upload_date", ""),
        "view_count": info.get("view_count"),
        "like_count": info.get("like_count"),
        "tags": (info.get("tags") or [])[:15],
        "description_excerpt": (info.get("description") or "")[:1500],
        "chapters": chapters,
        "focus_start_seconds": focus_start_seconds,
        "transcript_meta": transcript_meta,
        "telemetry": telemetry,
        "transcript": transcript_payload,
    }


def list_channel_candidates(
    channel_url: str,
    max_scan: int = 30,
    sort_mode: str = "mixed",
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """List recent channel uploads quickly using yt-dlp flat playlist extraction."""
    import yt_dlp

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": "in_playlist",
        "playlistend": max_scan,
        "skip_download": True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(channel_url, download=False)
    except Exception as exc:
        raise FetchError("FETCH_ERROR", f"Failed to scan channel {channel_url}: {exc}")

    if not info:
        raise FetchError("CHANNEL_EMPTY", f"No channel info returned for {channel_url}")

    raw_entries = [e for e in (info.get("entries") or []) if e and e.get("id")]
    if not raw_entries:
        raise FetchError("CHANNEL_EMPTY", f"No videos found at {channel_url}")

    # Normalize entries
    recent_list: list[dict[str, Any]] = []
    for idx, e in enumerate(raw_entries):
        vid = e["id"]
        recent_list.append({
            "video_id": vid,
            "url": f"https://www.youtube.com/watch?v={vid}",
            "title": e.get("title", ""),
            "duration": e.get("duration"),
            "view_count": e.get("view_count") or 0,
            "recent_rank": idx,
        })

    popular_list = sorted(recent_list, key=lambda x: x["view_count"], reverse=True)

    if sort_mode == "recent":
        ordered = recent_list
    elif sort_mode == "popular":
        ordered = popular_list
    else:
        # Interleave popular + recent (2 popular, 1 recent pattern) without duplicates
        ordered = []
        seen: set[str] = set()
        pi, ri = 0, 0
        pattern = ["popular", "popular", "recent"]
        step = 0
        while len(ordered) < len(recent_list):
            src = popular_list if pattern[step % len(pattern)] == "popular" else recent_list
            idx_ref = pi if src is popular_list else ri
            while idx_ref < len(src) and src[idx_ref]["video_id"] in seen:
                idx_ref += 1
            if idx_ref < len(src):
                item = src[idx_ref]
                seen.add(item["video_id"])
                ordered.append(item)
                idx_ref += 1
            if src is popular_list:
                pi = idx_ref
            else:
                ri = idx_ref
            step += 1
            if pi >= len(popular_list) and ri >= len(recent_list):
                break

    # Prioritize distinct stories first (recap channels often upload P1, P1-P3, COMPLETED of the same title)
    def title_tokens(title: str) -> set[str]:
        cleaned = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", title.lower())
        return {w for w in re.findall(r"[a-z0-9]+", cleaned) if len(w) > 2}

    distinct_first: list[dict[str, Any]] = []
    near_dupes: list[dict[str, Any]] = []
    accepted_token_sets: list[set[str]] = []
    for item in ordered:
        toks = title_tokens(item.get("title", ""))
        is_dupe = False
        if len(toks) >= 4:
            for prev in accepted_token_sets:
                union = toks | prev
                if union and (len(toks & prev) / len(union)) >= 0.65:
                    is_dupe = True
                    break
        if is_dupe:
            near_dupes.append(item)
        else:
            distinct_first.append(item)
            if toks:
                accepted_token_sets.append(toks)
    ordered = distinct_first + near_dupes

    channel_name = info.get("channel") or info.get("uploader") or info.get("title") or ""
    # Strip trailing " - Videos" / " - Shorts" from playlist title fallback
    channel_name = re.sub(r"\s*-\s*(Videos|Shorts)$", "", channel_name, flags=re.I).strip()
    channel_id = info.get("channel_id") or info.get("uploader_id") or ""
    uploader_id = info.get("uploader_id") or ""

    channel_meta = {
        "channel_name": channel_name,
        "channel_id": channel_id,
        "channel_handle": unquote(uploader_id) if uploader_id else "",
        "channel_slug": make_channel_slug(channel_name, uploader_id, channel_id),
        "scanned_url": channel_url,
        "scanned_video_count": len(recent_list),
        "recent_titles_sample": [
            {
                "video_id": x["video_id"],
                "title": x["title"],
                "duration_hms": format_hms(x["duration"]),
                "view_count": x["view_count"],
            }
            for x in recent_list[:12]
        ],
    }
    return channel_meta, ordered


def aggregate_channel_telemetry(videos: list[dict[str, Any]]) -> dict[str, Any]:
    if not videos:
        return {}
    wpms = [v["telemetry"]["estimated_wpm"] for v in videos if v["telemetry"]["estimated_wpm"] > 0]
    durs = [v["telemetry"]["duration_seconds"] for v in videos if v["telemetry"]["duration_seconds"] > 0]
    fp = [v["telemetry"]["pronoun_profile"]["first_person_pct"] for v in videos]
    sp = [v["telemetry"]["pronoun_profile"]["second_person_pct"] for v in videos]
    tp = [v["telemetry"]["pronoun_profile"]["third_person_pct"] for v in videos]

    return {
        "sampled_video_count": len(videos),
        "avg_wpm": round(sum(wpms) / len(wpms), 1) if wpms else 0.0,
        "wpm_range": [min(wpms), max(wpms)] if wpms else [0.0, 0.0],
        "avg_duration_hms": format_hms(sum(durs) / len(durs)) if durs else "0:00",
        "duration_range_hms": [format_hms(min(durs)), format_hms(max(durs))] if durs else ["0:00", "0:00"],
        "avg_pronoun_profile": {
            "first_person_pct": round(sum(fp) / len(fp), 1),
            "second_person_pct": round(sum(sp) / len(sp), 1),
            "third_person_pct": round(sum(tp) / len(tp), 1),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch YouTube video/channel metadata, transcripts, and style telemetry."
    )
    parser.add_argument("url", help="YouTube video URL, channel URL, @handle, or 11-char video ID")
    parser.add_argument("--mode", choices=["auto", "video", "channel"], default="auto")
    parser.add_argument("--format", choices=["auto", "long", "shorts"], default="auto")
    parser.add_argument("--count", type=int, default=3, help="Number of videos to sample for channels (default: 3)")
    parser.add_argument("--sort", choices=["mixed", "popular", "recent"], default="mixed")
    parser.add_argument("--lang", default="en", help="Preferred transcript language code (default: en)")
    parser.add_argument("--max-scan", type=int, default=30, help="Max recent channel entries to scan (default: 30)")
    parser.add_argument("--window-mode", choices=["auto", "full", "sampled"], default="auto")
    parser.add_argument("--save-full-transcript", help="Optional path to save full raw timestamped transcript (single video)")
    parser.add_argument("--output", help="Optional path to write full JSON output (prints compact summary to stdout)")

    args = parser.parse_args(argv)

    try:
        parsed = parse_youtube_target(args.url, mode_override=args.mode, format_override=args.format)

        if parsed["mode"] == "video":
            video_data = fetch_single_video(
                parsed["normalized_url"],
                lang=args.lang,
                window_mode=args.window_mode,
                focus_start_seconds=parsed["focus_start_seconds"],
                is_short_hint=(parsed["format"] == "shorts"),
                save_full_transcript=args.save_full_transcript,
            )
            result: dict[str, Any] = {
                "status": "ok",
                "mode": "video",
                "source_url": args.url,
                "channel_slug": video_data["channel_slug"],
                "video": video_data,
            }
            summary = {
                "status": "ok",
                "mode": "video",
                "channel_name": video_data["channel_name"],
                "channel_slug": video_data["channel_slug"],
                "title": video_data["title"],
                "duration_hms": video_data["telemetry"]["duration_hms"],
                "detected_format": video_data["telemetry"]["detected_format"],
                "total_words": video_data["telemetry"]["total_words"],
                "estimated_wpm": video_data["telemetry"]["estimated_wpm"],
                "dominant_pov": video_data["telemetry"]["dominant_pov"],
                "transcript_mode": video_data["transcript"]["transcript_mode"],
                "transcript_source": video_data["transcript_meta"],
                "focus_start_seconds": video_data["focus_start_seconds"],
                "output_file": args.output,
            }
        else:
            channel_meta, candidates = list_channel_candidates(
                parsed["normalized_url"],
                max_scan=max(args.count, args.max_scan),
                sort_mode=args.sort,
            )
            videos: list[dict[str, Any]] = []
            skipped: list[dict[str, Any]] = []
            for cand in candidates:
                if len(videos) >= args.count:
                    break
                try:
                    vdata = fetch_single_video(
                        cand["url"],
                        lang=args.lang,
                        window_mode=args.window_mode,
                        is_short_hint=(parsed["format"] == "shorts"),
                    )
                    videos.append(vdata)
                except FetchError as fe:
                    skipped.append({"video_id": cand["video_id"], "title": cand["title"], "error": fe.code})

            if not videos:
                raise FetchError(
                    "NO_TRANSCRIPT",
                    f"Scanned {len(candidates)} videos on channel '{channel_meta['channel_name']}' but none had accessible transcripts.",
                    details={"skipped": skipped[:10]},
                )

            # Refine channel metadata from first fully-fetched video if needed
            if not channel_meta["channel_name"] and videos[0]["channel_name"]:
                channel_meta["channel_name"] = videos[0]["channel_name"]
                channel_meta["channel_slug"] = videos[0]["channel_slug"]

            agg = aggregate_channel_telemetry(videos)
            result = {
                "status": "ok",
                "mode": "channel",
                "source_url": args.url,
                "channel": channel_meta,
                "channel_slug": channel_meta["channel_slug"],
                "aggregate_telemetry": agg,
                "videos": videos,
                "skipped_videos": skipped,
            }
            summary = {
                "status": "ok",
                "mode": "channel",
                "channel_name": channel_meta["channel_name"],
                "channel_slug": channel_meta["channel_slug"],
                "scanned_videos": channel_meta["scanned_video_count"],
                "sampled_videos": [
                    {
                        "video_id": v["video_id"],
                        "title": v["title"],
                        "duration_hms": v["telemetry"]["duration_hms"],
                        "view_count": v["view_count"],
                        "estimated_wpm": v["telemetry"]["estimated_wpm"],
                        "dominant_pov": v["telemetry"]["dominant_pov"],
                        "transcript_mode": v["transcript"]["transcript_mode"],
                    }
                    for v in videos
                ],
                "aggregate_telemetry": agg,
                "skipped_count": len(skipped),
                "output_file": args.output,
            }

        if args.output:
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    except FetchError as fe:
        err_payload = {
            "status": "error",
            "error_code": fe.code,
            "message": fe.message,
            "details": fe.details,
        }
        print(json.dumps(err_payload, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    except Exception as exc:
        err_payload = {
            "status": "error",
            "error_code": "UNEXPECTED_ERROR",
            "message": str(exc),
        }
        print(json.dumps(err_payload, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
