#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""
Parse a youtube-script-writer project into a deterministic production_manifest.json,
TTS chunk text files (with AI Studio <pause> tags and clean edge-tts variants),
image prompt sheets, and a 4-track audio (BGM/Ambience/SFX) shopping list.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

CUE_RE = re.compile(r"^\[(PANEL / SCENE|VISUAL|CUT / ZOOM|ON-SCREEN[^:\]]*|SFX|BGM SHIFT|MOTION|PAUSE)\s*:?\s*(.*?)\]\s*$")
PART_HEADER_RE = re.compile(r"^#\s+(.+)$")
SECTION_HEADER_RE = re.compile(r"^###\s+(?:\[([^\]]+)\]\s*)?(.+)$")

BGM_BUCKETS = [
    ("dread", ["dread", "ominous", "catastroph", "panic", "siege", "nocturnal", "siren", "funeral", "horror", "terror", "bleak"]),
    ("heist", ["heist", "corporate", "chess", "trading", "montage", "slick", "tactical", "pulse", "accelerating", "momentum", "clock"]),
    ("mercantile", ["mercantile", "adventurous", "percussion", "brisk", "confident", "expansive", "studio", "triumphant", "orchestral", "victory", "grand"]),
    ("finale", ["warm", "acoustic", "gentle", "resonant", "closing", "grounded", "bright"]),
    ("tension", ["cello", "drone", "tense", "confrontation", "strings", "low", "sharp", "cold", "anticipation", "suspense"]),
]

AMBIENCE_BUCKETS = [
    ("cave_dungeon", ["mine", "tunnel", "cave", "chamber", "goblin", "stone wheel", "rockfall", "crypt", "sewer", "drain", "subterranean"]),
    ("storm_siege", ["downpour", "thunder", "storm", "ridge", "muddy grass", "red portal", "blood-red", "valley", "lightning", "rooftop", "skylight"]),
    ("gate_crowd", ["plaza", "gate", "square", "crowd", "market", "alley", "tavern", "street", "road", "convoy", "camp", "parade", "steps", "steps"]),
    ("quiet_study", ["boardroom", "bank", "office", "marble", "assembly", "throne", "hall", "atrium", "citadel", "balcony", "study", "desk"]),
    ("rain_hall", ["rain", "candle", "pine", "lantern", "hearth", "porch", "oakhaven", "slum", "inn"]),
]

SFX_SLUG_MAP = [
    ("wood_crack", ["wood crack", "baton", "club", "splinter", "gavel", "table slam"]),
    ("heartbeat", ["heartbeat", "thump"]),
    ("ui_chime", ["ledger chime", "ui lock", "digital", "ping", "chime"]),
    ("coins", ["coin", "silver clatter", "silver bar", "gold"]),
    ("parchment", ["paper", "parchment", "quill", "scroll", "tear"]),
    ("wax_stamp", ["wax stamp", "stamp thud", "thud"]),
    ("door_slam", ["door slam", "oak doors", "bolts", "pounding", "knock", "iron slam"]),
    ("bowstring", ["bowstring", "arrow", "crossbow", "twang"]),
    ("sword_clang", ["steel clang", "metal", "armor", "chain", "handcuff", "blade", "shield", "buckle"]),
    ("portal_shatter", ["shatter", "crystal", "teleport", "portal", "whoosh", "shockwave", "boom", "avalanche"]),
    ("bells", ["bell", "cathedral", "alarm", "gong"]),
    ("hoofbeats", ["hoofbeat", "carriage", "wagon"]),
    ("clock_tick", ["clock", "watch", "tick"]),
    ("crowd_gasp", ["cheer", "crowd", "gasp", "scream", "laugh", "roar", "shout", "mob"]),
    ("rain_thunder", ["rain", "thunder", "wind"]),
    ("silence", ["silence", "dead silence"]),
]


def classify_bucket(text: str, buckets: list[tuple[str, list[str]]], default: str) -> str:
    low = text.lower()
    for name, keywords in buckets:
        if any(kw in low for kw in keywords):
            return name
    return default


def extract_sfx_stems(sfx_text: str) -> list[dict]:
    parts = [p.strip() for p in re.split(r"->|→", sfx_text) if p.strip()]
    stems = []
    for idx, raw in enumerate(parts):
        slug = classify_bucket(raw, SFX_SLUG_MAP, "ui_chime")
        stems.append({
            "raw": raw,
            "slug": slug,
            "offset_sec": round(idx * 0.85, 2),
            "is_silence": slug == "silence",
        })
    return stems


def clean_spoken_text(text: str) -> str:
    # Strip markdown bold/italics/backticks while keeping natural punctuation
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    t = re.sub(r"\*(.+?)\*", r"\1", t)
    t = re.sub(r"`(.+?)`", r"\1", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def enrich_gemini_tts_syntax(text: str, seg: dict) -> str:
    """
    Tastefully inject native gemini-3.8-flash-tts <expression> tags based on explicit
    script cues and beats (never over-spammed; strictly from the verified 40-tag set:
    short pause, long pause, sighs, exhales, chuckles, cough, gasp, grunt, whispers,
    snort, throat-clearing, heavy breath).
    """
    out = text
    low = out.lower()
    # Map explicit narrative acting beats to natural inline tags (at most 1 vocal tag per paragraph)
    if "chuckle" in low or "barked a short, harsh laugh" in low or "laughed aloud" in low:
        out = re.sub(r'^(")', r'<chuckles> \1', out, count=1)
    elif "whispered" in low or "breathed" in low:
        out = re.sub(r'^(")', r'<whispers> \1', out, count=1)
    elif "exhaled" in low or "sighed" in low:
        out = re.sub(r'^(")', r'<sighs> \1', out, count=1)
    elif "wheezed" in low or "coughed" in low or "croaked" in low:
        out = re.sub(r'^(")', r'<cough> \1', out, count=1)
    elif "gasped" in low or "chest heaving" in low:
        out = re.sub(r'^(")', r'<gasp> \1', out, count=1)
    elif "grunted" in low or "growled" in low:
        out = re.sub(r'^(")', r'<grunt> \1', out, count=1)
    elif "snorted" in low:
        out = re.sub(r'^(")', r'<snort> \1', out, count=1)

    prefix_tags: list[str] = []
    if seg["pause_before_sec"] >= 1.5:
        prefix_tags.append("<long pause>")
    elif any(x["is_silence"] for x in seg["sfx"]) or seg.get("hud_id"):
        prefix_tags.append("<short pause>")

    return (" ".join(prefix_tags) + " " + out).strip() if prefix_tags else out


def parse_markdown_part(
    md_path: Path,
    part_id: str,
    max_chunk_words: int = 420,
    max_panel_words: int = 55,
) -> dict:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    title = part_id
    current_section = "Opening"
    current_bgm = "tension"
    current_ambience = "rain_hall"
    current_panel_id = None
    current_panel_prompt = ""
    current_panel_words = 0
    sub_beat_idx = 1
    panel_counter = 0
    hud_counter = 0

    panels: list[dict] = []
    huds: list[dict] = []
    segments: list[dict] = []

    pending_panel: dict | None = None
    pending_hud: dict | None = None
    pending_sfx: list[dict] = []
    pending_motion: str | None = None
    pending_pause_sec: float = 0.0

    for line_no, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line:
            continue
        m_part = PART_HEADER_RE.match(line)
        if m_part and title == part_id:
            title = m_part.group(1).strip()
            continue
        m_sec = SECTION_HEADER_RE.match(line)
        if m_sec:
            current_section = m_sec.group(2).strip()
            continue
        # Ignore standalone markdown horizontal rules, H2 section labels, or metadata bullets in teaser_short.md
        if line in ("---", "***") or line.startswith("## ") or (part_id == "teaser_short" and line.startswith("- **")):
            continue

        m_cue = CUE_RE.match(line)
        if m_cue:
            cue_type = m_cue.group(1).strip()
            cue_body = m_cue.group(2).strip()
            if cue_type in ("PANEL / SCENE", "VISUAL", "CUT / ZOOM"):
                panel_counter += 1
                pid = f"{part_id}_panel_{panel_counter:02d}"
                current_ambience = classify_bucket(cue_body, AMBIENCE_BUCKETS, current_ambience)
                pending_panel = {
                    "id": pid,
                    "part_id": part_id,
                    "section": current_section,
                    "prompt": cue_body,
                    "ambience": current_ambience,
                    "line": line_no,
                }
                panels.append(pending_panel)
                current_panel_id = pid
                current_panel_prompt = cue_body
                current_panel_words = 0
                sub_beat_idx = 1
            elif cue_type.startswith("ON-SCREEN"):
                hud_counter += 1
                hid = f"{part_id}_hud_{hud_counter:02d}"
                hud_label = cue_type.replace("ON-SCREEN", "").strip(" /:-") or "QUANT LEDGER"
                pending_hud = {
                    "id": hid,
                    "part_id": part_id,
                    "label": hud_label,
                    "text": cue_body,
                    "line": line_no,
                }
                huds.append(pending_hud)
                # Augment the current panel prompt so art generators natively render a diegetic floating manhwa screen
                hud_visual_desc = (
                    f"Featuring an in-scene diegetic translucent glowing cyan/blue floating holographic status window "
                    f"in 3D perspective ALWAYS right in front of the MAIN CHARACTER (MC)'s hand or chest (never in front of side characters), displaying: [{hud_label}: {cue_body}]. "
                    f"Neon cyan glowing borders, gold corner filigree, floating mana motes, authentic Korean webtoon system interface."
                )
                if pending_panel:
                    pending_panel["prompt"] += f" | {hud_visual_desc}"
                elif panels:
                    panels[-1]["prompt"] += f" | {hud_visual_desc}"
            elif cue_type == "BGM SHIFT":
                current_bgm = classify_bucket(cue_body, BGM_BUCKETS, current_bgm)
            elif cue_type == "SFX":
                stems = extract_sfx_stems(cue_body)
                pending_sfx.extend(stems)
                if any(s["slug"] == "rain_thunder" for s in stems):
                    if "thunder" in cue_body.lower():
                        current_ambience = "storm_siege"
                    elif current_ambience not in ("storm_siege", "cave_dungeon"):
                        current_ambience = "rain_hall"
            elif cue_type == "MOTION":
                pending_motion = cue_body
            elif cue_type == "PAUSE":
                m_num = re.search(r"([0-9]+(?:\.[0-9]+)?)", cue_body)
                pending_pause_sec = float(m_num.group(1)) if m_num else 1.5
            continue

        # Spoken prose line
        spoken = clean_spoken_text(line)
        if not spoken:
            continue
        seg_words = len(spoken.split())
        if current_panel_id is None:
            panel_counter += 1
            pid = f"{part_id}_panel_{panel_counter:02d}"
            current_panel_prompt = f"Dark fantasy manhwa establishing shot for {title}, {current_section}"
            panels.append({
                "id": pid,
                "part_id": part_id,
                "section": current_section,
                "prompt": current_panel_prompt,
                "ambience": current_ambience,
                "line": line_no,
            })
            current_panel_id = pid
            current_panel_words = 0
            sub_beat_idx = 1
        elif max_panel_words > 0 and current_panel_words >= max_panel_words:
            # Automatically subdivide long narrative holds so visuals always match spoken action in the room
            sub_beat_idx += 1
            base_id = re.sub(r"_[a-z]$", "", current_panel_id)
            sub_letter = chr(ord("a") + sub_beat_idx - 1)
            pid = f"{base_id}_{sub_letter}"
            # Build a room-anchored prompt from the spoken beat itself
            beat_snippet = spoken[:160].rstrip(" ,;:-")
            sub_prompt = f"Room-flow reaction/action shot matching narration in '{current_section}' (ambience: {current_ambience}): {beat_snippet}"
            pending_panel = {
                "id": pid,
                "part_id": part_id,
                "section": current_section,
                "prompt": sub_prompt,
                "ambience": current_ambience,
                "line": line_no,
            }
            panels.append(pending_panel)
            current_panel_id = pid
            current_panel_words = 0

        seg = {
            "seg_id": f"{part_id}_s{len(segments)+1:03d}",
            "section": current_section,
            "text": spoken,
            "words": seg_words,
            "panel_id": current_panel_id,
            "new_panel": pending_panel is not None,
            "hud_id": pending_hud["id"] if pending_hud else None,
            "bgm": current_bgm,
            "ambience": current_ambience,
            "sfx": pending_sfx,
            "motion": pending_motion,
            "pause_before_sec": pending_pause_sec,
        }
        segments.append(seg)
        current_panel_words += seg_words
        pending_panel = None
        pending_hud = None
        pending_sfx = []
        pending_motion = None
        pending_pause_sec = 0.0

    # Group segments into TTS chunks (~350-420 words max, respecting paragraph/section boundaries)
    chunks: list[dict] = []
    buf_segs: list[dict] = []
    buf_words = 0

    def flush_chunk() -> None:
        nonlocal buf_segs, buf_words
        if not buf_segs:
            return
        cid = f"{part_id}_c{len(chunks)+1:02d}"
        ai_lines = []
        plain_lines = []
        for s in buf_segs:
            ai_lines.append(enrich_gemini_tts_syntax(s["text"], s))
            plain_lines.append(s["text"])
        chunks.append({
            "chunk_id": cid,
            "part_id": part_id,
            "segment_ids": [s["seg_id"] for s in buf_segs],
            "words": buf_words,
            "text_plain": "\n\n".join(plain_lines),
            "text_aistudio": "\n\n".join(ai_lines),
        })
        buf_segs = []
        buf_words = 0

    for seg in segments:
        if buf_segs and (buf_words + seg["words"] > max_chunk_words):
            flush_chunk()
        buf_segs.append(seg)
        buf_words += seg["words"]
    flush_chunk()

    return {
        "part_id": part_id,
        "source_file": str(md_path),
        "title": title,
        "total_words": sum(s["words"] for s in segments),
        "segments_count": len(segments),
        "panels_count": len(panels),
        "huds_count": len(huds),
        "chunks_count": len(chunks),
        "panels": panels,
        "huds": huds,
        "segments": segments,
        "chunks": chunks,
    }


def parse_parts_arg(parts_arg: str, available: list[int]) -> list[int]:
    if parts_arg.strip().lower() == "all":
        return available
    selected: list[int] = []
    for tok in parts_arg.split(","):
        tok = tok.strip()
        if not tok:
            continue
        if "-" in tok:
            a, b = tok.split("-", 1)
            selected.extend(range(int(a), int(b) + 1))
        else:
            selected.append(int(tok))
    return [p for p in sorted(set(selected)) if p in available]


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse youtube-script-writer story into production manifest.")
    parser.add_argument("story_dir", type=Path, help="Path to story directory (contains parts/ and 00_master_bible.md)")
    parser.add_argument("--parts", default="all", help="Parts to include: 'all', '1', '1-3', or '1,2'")
    parser.add_argument("--include-short", action="store_true", help="Also parse teaser_short.md if present")
    parser.add_argument("--max-chunk-words", type=int, default=420, help="Target max words per TTS chunk")
    parser.add_argument("--max-panel-words", type=int, default=32, help="Auto-split long narrative holds after N words (~8-12s max per panel for high room/action synchronization)")
    parser.add_argument("--short-max-panel-words", type=int, default=18, help="Auto-split Shorts after N words (~4-7s max per panel)")
    args = parser.parse_args()

    story_dir = args.story_dir.resolve()
    parts_dir = story_dir / "parts"
    part_files = sorted(parts_dir.glob("part_*.md"))
    available_nums = [int(re.search(r"part_(\d+)\.md$", p.name).group(1)) for p in part_files]
    selected_nums = parse_parts_arg(args.parts, available_nums)

    prod_dir = story_dir / "production"
    chunks_dir = prod_dir / "audio" / "tts_chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    for sub in ["audio/raw_wav", "audio/parts", "assets/bgm", "assets/ambience", "assets/sfx", "assets/characters", "assets/panels", "assets/clips", "assets/hud", "assets/thumbnails", "rendered"]:
        (prod_dir / sub).mkdir(parents=True, exist_ok=True)

    manifest_parts = []
    all_sfx_slugs: set[str] = set()
    all_bgm_buckets: set[str] = set()
    all_amb_buckets: set[str] = set()

    for num in selected_nums:
        pfile = parts_dir / f"part_{num:02d}.md"
        pid = f"p{num:02d}"
        parsed = parse_markdown_part(pfile, pid, args.max_chunk_words, args.max_panel_words)
        manifest_parts.append(parsed)

    teaser_parsed = None
    teaser_path = story_dir / "teaser_short.md"
    if args.include_short and teaser_path.exists():
        teaser_parsed = parse_markdown_part(teaser_path, "teaser_short", max_chunk_words=300, max_panel_words=args.short_max_panel_words)

    all_units = manifest_parts + ([teaser_parsed] if teaser_parsed else [])
    for unit in all_units:
        for ch in unit["chunks"]:
            (chunks_dir / f"{ch['chunk_id']}_aistudio.txt").write_text(ch["text_aistudio"] + "\n", encoding="utf-8")
            (chunks_dir / f"{ch['chunk_id']}_plain.txt").write_text(ch["text_plain"] + "\n", encoding="utf-8")
        for seg in unit["segments"]:
            all_bgm_buckets.add(seg["bgm"])
            all_amb_buckets.add(seg["ambience"])
            for s in seg["sfx"]:
                if not s["is_silence"]:
                    all_sfx_slugs.add(s["slug"])

    manifest = {
        "story_dir": str(story_dir),
        "selected_parts": selected_nums,
        "parts": manifest_parts,
        "teaser_short": teaser_parsed,
        "required_audio": {
            "bgm": sorted(all_bgm_buckets),
            "ambience": sorted(all_amb_buckets),
            "sfx": sorted(all_sfx_slugs),
        },
        "totals": {
            "parts": len(manifest_parts),
            "words": sum(u["total_words"] for u in manifest_parts),
            "panels": sum(u["panels_count"] for u in all_units),
            "huds": sum(u["huds_count"] for u in all_units),
            "chunks": sum(u["chunks_count"] for u in all_units),
        },
    }

    (prod_dir / "production_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Emit verified Google AI Studio gemini-3.8-flash-tts recipe config
    tts_recipe = {
        "playground_url": "https://aistudio.google.com/generate-speech?model=gemini-3.8-flash-tts",
        "model": "gemini-3.8-flash-tts",
        "api_version": "v1beta",
        "mode": "single-speaker",
        "voice_category": "Storyteller",
        "recommended_voice": "Enzo",
        "backup_voices": ["Sami", "Riko", "Brio"],
        "style_preset": "Narration",
        "custom_style_directive": "Commanding, calm, slightly dry dark-fantasy audiobook narrator around 155 WPM; crisp vocal modulation for blunt veteran, cold mage, and gritty street-boss dialogue; natural dramatic pauses.",
        "temperature": 0.85,
        "output_pcm_format": "audio/L16;rate=24000 (16-bit mono WAV)",
        "supported_expression_tags_used": ["<short pause>", "<long pause>", "<chuckles>", "<whispers>", "<sighs>", "<cough>", "<gasp>", "<grunt>", "<snort>"],
    }
    (prod_dir / "audio" / "aistudio_tts_config.json").write_text(json.dumps(tts_recipe, indent=2), encoding="utf-8")

    # Emit readable image prompt sheet
    prompt_lines = [
        "# Storyboard Image Prompt Sheet (Authentic Korean Manhwa / Webtoon Recap Aesthetic)",
        "",
        "Global Style Directive (append to every panel): `Dark fantasy Korean webtoon / manhwa illustration, crisp expressive ink linework, dramatic chiaroscuro rim lighting, rich painterly shading. Multi-tier manhwa comic strip framing with clean panel gutters. Any system status windows or quant ledger stats MUST be rendered as an IN-SCENE DIEGETIC translucent glowing cyan-blue holographic screen floating in 3D perspective in front of the character (neon cyan borders, gold corner filigree, floating mana motes). ZERO external dark overlay boxes, ZERO synthetic bottom banners, ZERO watermarks.`",
        "",
    ]
    for unit in all_units:
        prompt_lines.append(f"## {unit['part_id']} — {unit['title']} ({unit['panels_count']} panels)")
        for p in unit["panels"]:
            prompt_lines.append(f"- **`{p['id']}`** (`{p['section']}`, ambience: `{p['ambience']}`): {p['prompt']}")
        prompt_lines.append("")
    (prod_dir / "image_prompts.md").write_text("\n".join(prompt_lines), encoding="utf-8")

    # Emit character reference sheet prompts from 00_master_bible.md Cast Bible table
    bible_path = story_dir / "00_master_bible.md"
    char_lines = [
        "# Character Reference Sheet Prompts (Generate FIRST & Upload as Reference for Every Scene)",
        "",
        "Global Style Directive: `Dark fantasy Korean webtoon / manhwa character reference sheet, clean front portrait + 3/4 upper-body pose on neutral dark-slate studio background, sharp dark ink linework, dramatic rim lighting, ZERO text, ZERO labels, ZERO speech bubbles.`",
        "",
    ]
    if bible_path.exists():
        in_cast = False
        for raw_b in bible_path.read_text(encoding="utf-8").splitlines():
            st = raw_b.strip()
            if st.startswith("## Cast Bible"):
                in_cast = True
                continue
            if in_cast and st.startswith("## "):
                break
            if in_cast and st.startswith("|") and not st.startswith("| ---") and not st.startswith("| :---") and not st.lower().startswith("| character"):
                cols = [c.strip().replace("**", "") for c in st.strip("|").split("|")]
                if len(cols) >= 3 and cols[0]:
                    slug = re.sub(r"[^a-z0-9]+", "_", cols[0].lower()).strip("_")
                    role = cols[1]
                    status = cols[2]
                    char_lines.append(f"- **`{slug}.png`** ({cols[0]} — {role}): Dark fantasy Korean manhwa character sheet of {cols[0]} ({role}; {status}). Sharp ink linework, neutral dark slate background, ZERO text.")
    (prod_dir / "character_sheet_prompts.md").write_text("\n".join(char_lines) + "\n", encoding="utf-8")

    # Emit 4-track audio shopping list
    shop_lines = [
        "# 4-Track Audio Shopping List (YouTube Studio Audio Library — NO_COST)",
        "",
        "## Track 3: BGM Mood Loops (`production/assets/bgm/<slug>.mp3`)",
        *[f"- `{b}.mp3`" for b in sorted(all_bgm_buckets)],
        "",
        "## Track 2: Continuous Environment Ambience (`production/assets/ambience/<slug>.mp3`)",
        *[f"- `{a}.mp3`" for a in sorted(all_amb_buckets)],
        "",
        "## Track 4: Spot SFX Stems (`production/assets/sfx/<slug>.mp3`)",
        *[f"- `{s}.mp3`" for s in sorted(all_sfx_slugs)],
        "",
    ]
    (prod_dir / "audio_shopping_list.md").write_text("\n".join(shop_lines), encoding="utf-8")

    print(json.dumps({
        "status": "ok",
        "manifest": str(prod_dir / "production_manifest.json"),
        "totals": manifest["totals"],
        "required_audio": manifest["required_audio"],
    }, indent=2))


if __name__ == "__main__":
    main()
