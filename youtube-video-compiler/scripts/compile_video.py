#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "pillow>=10.0.0",
# ]
# ///
"""
4-Track Cinema Audio + Reference-Channel Canvas Video Compiler (FFmpeg + Pillow).
- Canvas (16:9 long-form): Full-bleed Gaussian-blurred darkened BG + bordered tilted foreground
  manhwa panel with soft shadow, continuous smooth Ken Burns pan/zoom, hard cuts, optional
  full-bleed 16:9 animated .mp4 hero drop-ins, and translucent Pillow HUD ledger overlays.
- Canvas (9:16 Teaser Short): Full-bleed vertical zoom/pan + bold hook caption + HUD overlays.
- Audio (4 Tracks): Narration (-14 LUFS) + Continuous Environment Ambience (-31 dB) +
  Mood-Switched Ducked BGM (-28 dB) + Chained Spot SFX (-16 dB) + Silence Cutouts.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
from storyboard_edit import read_edit
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont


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


def free_disk_gb(path: Path) -> float:
    return shutil.disk_usage(path).free / (1024 ** 3)


def ensure_procedural_fallbacks(prod_dir: Path) -> None:
    """Create lightweight clean procedural UI chimes & subtle noise ambience ONLY if missing."""
    sfx_dir = prod_dir / "assets" / "sfx"
    amb_dir = prod_dir / "assets" / "ambience"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    amb_dir.mkdir(parents=True, exist_ok=True)

    # Clean metallic digital ledger chime (0.55s)
    chime = sfx_dir / "ui_chime.mp3"
    if not chime.exists():
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "sine=frequency=1180:duration=0.45",
            "-f", "lavfi", "-i", "sine=frequency=1770:duration=0.45",
            "-filter_complex", "[0:a][1:a]amix=inputs=2,afade=t=in:d=0.015,afade=t=out:st=0.08:d=0.35,volume=0.45",
            "-ar", "48000", "-ac", "2", "-b:a", "128k", str(chime),
        ])

    # Deep low heartbeat thump (0.65s)
    hb = sfx_dir / "heartbeat.mp3"
    if not hb.exists():
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "sine=frequency=58:duration=0.22",
            "-f", "lavfi", "-i", "sine=frequency=48:duration=0.22",
            "-filter_complex", "[0:a]afade=t=out:st=0.04:d=0.18[a];[1:a]adelay=260|260,afade=t=out:st=0.04:d=0.18[b];[a][b]amix=inputs=2,volume=1.3",
            "-ar", "48000", "-ac", "2", "-b:a", "128k", str(hb),
        ])

    # Subtle filtered rain/room tone fallbacks if an ambience file wasn't downloaded
    for slug, lo, hi, vol in [
        ("rain_hall", 250, 3200, 0.08),
        ("gate_crowd", 180, 1800, 0.07),
        ("cave_dungeon", 70, 550, 0.11),
        ("storm_siege", 120, 4200, 0.12),
        ("quiet_study", 90, 800, 0.04),
    ]:
        p = amb_dir / f"{slug}.mp3"
        if not p.exists():
            run_cmd([
                "ffmpeg", "-y", "-v", "error",
                "-f", "lavfi", "-i", "anoisesrc=c=pink:r=48000:d=30",
                "-af", f"highpass=f={lo},lowpass=f={hi},volume={vol},afade=t=in:d=1.5,afade=t=out:st=28.5:d=1.5",
                "-ar", "48000", "-ac", "2", "-b:a", "96k", str(p),
            ])


def find_panel_asset(prod_dir: Path, panel_id: str, fallback_pool: list[Path], allow_fallback: bool = False) -> tuple[Path, bool]:
    clips_dir = prod_dir / "assets" / "clips"
    panels_dir = prod_dir / "assets" / "panels"
    for ext in (".mp4", ".mov", ".webm"):
        cand = clips_dir / f"{panel_id}{ext}"
        if cand.exists():
            return cand, True
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        cand = panels_dir / f"{panel_id}{ext}"
        if cand.exists():
            return cand, False
    if allow_fallback and fallback_pool:
        idx = abs(hash(panel_id)) % len(fallback_pool)
        return fallback_pool[idx], False
    raise FileNotFoundError(f"Missing exact panel artwork for '{panel_id}' in {panels_dir} (random fallback disabled; generate the missing panel or pass --allow-fallback)")


def build_manhwa_card_canvas(src_img: Path, out_jpg: Path, vertical: bool = False, tilt_deg: float = 0.0) -> None:
    """
    Pre-composite the Reference-Channel Canvas once in Pillow at oversampled resolution
    (2112x1188 for 16:9, 1188x2112 for 9:16) so FFmpeg can smoothly pan/zoom at blazing CPU speed.
    """
    cw, ch = (1188, 2112) if vertical else (2112, 1188)
    im = Image.open(src_img).convert("RGBA")

    # 1. Full-bleed Gaussian-blurred, darkened background derived from the same art
    scale_bg = max(cw / im.width, ch / im.height)
    bg = im.resize((int(im.width * scale_bg) + 2, int(im.height * scale_bg) + 2), Image.Resampling.LANCZOS)
    left = (bg.width - cw) // 2
    top = (bg.height - ch) // 2
    bg = bg.crop((left, top, left + cw, top + ch))
    bg = bg.filter(ImageFilter.GaussianBlur(radius=30))
    bg = ImageEnhance.Brightness(bg).enhance(0.56)
    bg = ImageEnhance.Contrast(bg).enhance(1.06)

    if vertical:
        # For 9:16 Short: bold clean card centered at 90% width
        target_w = int(cw * 0.90)
        scale_fg = target_w / im.width
        fg_w, fg_h = target_w, min(int(ch * 0.68), int(im.height * scale_fg))
        fg = im.resize((fg_w, int(im.height * scale_fg)), Image.Resampling.LANCZOS)
        if fg.height > fg_h:
            ct = (fg.height - fg_h) // 2
            fg = fg.crop((0, ct, fg.width, ct + fg_h))
    else:
        # Reference-channel 16:9 framed manhwa card (~64% width, max 88% height)
        max_w, max_h = int(cw * 0.66), int(ch * 0.88)
        scale_fg = min(max_w / im.width, max_h / im.height)
        fg = im.resize((int(im.width * scale_fg), int(im.height * scale_fg)), Image.Resampling.LANCZOS)

    # Add 4px crisp dark comic border + 1px subtle metallic inner highlight
    border = 5
    framed = Image.new("RGBA", (fg.width + border * 2, fg.height + border * 2), (12, 12, 16, 255))
    framed.paste(fg, (border, border))
    d = ImageDraw.Draw(framed)
    d.rectangle([0, 0, framed.width - 1, framed.height - 1], outline=(0, 0, 0, 255), width=3)
    d.rectangle([border - 1, border - 1, framed.width - border, framed.height - border], outline=(215, 190, 130, 90), width=1)

    # Soft drop shadow layer
    pad = 48
    card_layer = Image.new("RGBA", (framed.width + pad * 2, framed.height + pad * 2), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (framed.width, framed.height), (0, 0, 0, 195))
    card_layer.paste(shadow, (pad + 10, pad + 14))
    card_layer = card_layer.filter(ImageFilter.GaussianBlur(radius=16))
    card_layer.paste(framed, (pad, pad), framed)

    if abs(tilt_deg) > 0.05:
        card_layer = card_layer.rotate(tilt_deg, resample=Image.Resampling.BICUBIC, expand=True)

    px = (cw - card_layer.width) // 2
    py = (ch - card_layer.height) // 2 - (40 if vertical else 0)
    bg.paste(card_layer, (px, py), card_layer)
    bg.convert("RGB").save(out_jpg, "JPEG", quality=92)


def render_clip_segment(
    prod_dir: Path,
    asset_path: Path,
    is_video: bool,
    duration: float,
    out_mp4: Path,
    vertical: bool,
    idx: int,
    hud_png: Path | None,
    work_dir: Path,
    full_bleed: bool = False,
    masks: tuple = (),
    exact: bool = False,
) -> None:
    tw, th = (1080, 1920) if vertical else (1920, 1080)
    dur = duration if exact else max(0.35, duration)
    fps = 30

    if is_video:
        # Handle 10s Start->End animated clips cleanly even if the spoken beat is >10s:
        # Hold the matching still panel with gentle Ken Burns for (dur - clip_dur), then transition seamlessly into the 10s animated clip!
        clip_dur = ffprobe_duration(asset_path)
        still_path = next((p for ext in (".png", ".jpg", ".jpeg", ".webp") if (p := prod_dir / "assets" / "panels" / f"{asset_path.stem}{ext}").exists()), None)
        if not exact and dur > clip_dur + 1.0 and still_path is not None:
            hold_dur = dur - clip_dur
            hold_mp4 = work_dir / f"hold_{idx:03d}.mp4"
            anim_mp4 = work_dir / f"anim_{idx:03d}.mp4"
            render_clip_segment(prod_dir, still_path, False, hold_dur, hold_mp4, vertical, idx, None, work_dir, full_bleed)
            render_clip_segment(prod_dir, asset_path, True, clip_dur, anim_mp4, vertical, idx, None, work_dir, full_bleed)
            clist = work_dir / f"_ha_{idx:03d}.txt"
            clist.write_text(f"file '{hold_mp4.resolve()}'\nfile '{anim_mp4.resolve()}'\n", encoding="utf-8")
            run_cmd(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(clist), "-c", "copy", str(out_mp4)])
            if hud_png and hud_png.exists():
                hud_tmp = work_dir / f"hudtmp_{idx:03d}.mp4"
                out_mp4.rename(hud_tmp)
                hud_end = max(1.2, dur - 0.25)
                fc = (
                    f"[1:v]format=rgba,fade=t=in:st=0.25:d=0.35:alpha=1,fade=t=out:st={hud_end:.2f}:d=0.35:alpha=1[hud];"
                    f"[0:v][hud]overlay=0:0:shortest=1[vout]"
                )
                run_cmd([
                    "ffmpeg", "-y", "-v", "error", "-i", str(hud_tmp), "-loop", "1", "-framerate", str(fps), "-i", str(hud_png),
                    "-filter_complex", fc, "-map", "[vout]", "-t", f"{dur:.3f}",
                    "-c:v", "libx264", "-preset", "faster", "-crf", "23", "-pix_fmt", "yuv420p", "-an", str(out_mp4),
                ])
            return
        vf = f"scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},fps={fps},format=yuv420p"
        inputs = ["-stream_loop", "-1", "-i", str(asset_path)]
    elif full_bleed and not vertical:
        # Preserve the entire composition, including panel gutters and safe areas.
        inputs = ["-loop", "1", "-framerate", str(fps), "-i", str(asset_path)]
        vf = f"scale={tw}:{th}:force_original_aspect_ratio=decrease,pad={tw}:{th}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p"
    else:
        tilt = (-0.7 if idx % 3 == 1 else (0.7 if idx % 3 == 2 else 0.0)) if not vertical else 0.0
        comp_jpg = work_dir / f"comp_{idx:03d}.jpg"
        build_manhwa_card_canvas(asset_path, comp_jpg, vertical=vertical, tilt_deg=tilt)
        # Smooth continuous Ken Burns slow pan/crop over oversampled 2112x1188 canvas (10x faster than zoompan!)
        cw, ch = (1188, 2112) if vertical else (2112, 1188)
        dx = cw - tw  # 192px horizontal travel
        dy = ch - th  # 108px vertical travel
        mode = idx % 4
        if mode == 0:
            x_expr = f"({dx}/2)*(t/{dur:.3f})"
            y_expr = f"({dy}/2)*(1 - t/{dur:.3f})"
        elif mode == 1:
            x_expr = f"{dx} - ({dx}/2)*(t/{dur:.3f})"
            y_expr = f"({dy}/2)*(t/{dur:.3f})"
        elif mode == 2:
            x_expr = f"({dx}/2)"
            y_expr = f"{dy}*(t/{dur:.3f})"
        else:
            x_expr = f"{dx}*(1 - t/{dur:.3f})"
            y_expr = f"({dy}/2)"
        vf = f"crop={tw}:{th}:x='{x_expr}':y='{y_expr}',fps={fps},format=yuv420p"
        inputs = ["-loop", "1", "-framerate", str(fps), "-i", str(comp_jpg)]

    for x, y, w, h in masks:
        vf += f",drawbox=x=iw*{x}:y=ih*{y}:w=iw*{w}:h=ih*{h}:color=black:t=fill"
    cmd = ["ffmpeg", "-y", "-v", "error", *inputs]
    if hud_png and hud_png.exists():
        hud_end = max(1.2, dur - 0.25)
        cmd.extend(["-loop", "1", "-framerate", str(fps), "-i", str(hud_png)])
        fc = (
            f"[0:v]{vf}[base];"
            f"[1:v]format=rgba,fade=t=in:st=0.25:d=0.35:alpha=1,fade=t=out:st={hud_end:.2f}:d=0.35:alpha=1[hud];"
            f"[base][hud]overlay=0:0:shortest=1[vout]"
        )
        if exact:
            fc = f"[0:v]{vf}[base];[base][1:v]overlay=0:0:shortest=1[vout]"
        cmd.extend(["-filter_complex", fc, "-map", "[vout]"])
    else:
        cmd.extend(["-vf", vf])

    cmd.extend([
        "-t", f"{dur:.3f}",
        "-c:v", "libx264", "-preset", "faster", "-crf", "23",
        "-pix_fmt", "yuv420p", "-an",
        str(out_mp4),
    ])
    run_cmd(cmd)


def build_4track_audio(prod_dir: Path, unit_timing: dict, out_m4a: Path, work_dir: Path) -> None:
    """
    Mix Track 1 (VO -14 LUFS) + Track 2 (Environment Ambience -31 dB) +
    Track 3 (BGM -28 dB) + Track 4 (Chained Spot SFX -16 dB) with Silence Dropouts.
    """
    local_vo = prod_dir / "audio" / "parts" / (unit_timing["part_id"] + ".mp3")
    vo_path = local_vo if local_vo.is_file() else Path(unit_timing["audio_file"])
    total_dur = float(unit_timing["duration"])
    segs = unit_timing["segments"]

    # Pick dominant BGM and ambience per part (or switch per block)
    bgm_dir = prod_dir / "assets" / "bgm"
    amb_dir = prod_dir / "assets" / "ambience"
    sfx_dir = prod_dir / "assets" / "sfx"

    available_bgm = sorted(bgm_dir.glob("*.mp3"))
    available_amb = sorted(amb_dir.glob("*.mp3"))

    def resolve_bed(directory: Path, slug: str, fallback: list[Path]) -> Path | None:
        c = directory / f"{slug}.mp3"
        if c.exists():
            return c
        return fallback[0] if fallback else None

    # Build contiguous runs for BGM and Ambience beds
    def build_bed_track(key: str, directory: Path, fallback: list[Path], out_wav: Path, gain_db: str) -> Path | None:
        runs: list[tuple[str, float, float]] = []
        for s in segs:
            val = s[key]
            if runs and runs[-1][0] == val:
                runs[-1] = (val, runs[-1][1], s["end"])
            else:
                runs.append((val, s["start"], s["end"]))
        if not runs:
            return None
        parts_list = []
        for idx, (slug, st, en) in enumerate(runs):
            dur = max(0.2, en - st)
            bed = resolve_bed(directory, slug, fallback)
            if bed is None:
                continue
            seg_out = work_dir / f"{key}_{idx:03d}.mp3"
            fd = min(1.2, dur / 3.0)
            run_cmd([
                "ffmpeg", "-y", "-v", "error",
                "-stream_loop", "-1", "-i", str(bed),
                "-t", f"{dur:.3f}",
                "-af", f"volume={gain_db},afade=t=in:d={fd:.2f},afade=t=out:st={max(0, dur - fd):.2f}:d={fd:.2f}",
                "-ar", "48000", "-ac", "2", "-b:a", "128k",
                str(seg_out),
            ])
            parts_list.append(seg_out)
        if not parts_list:
            return None
        lst = work_dir / f"_{key}_list.txt"
        lst.write_text("\n".join(f"file '{p.resolve()}'" for p in parts_list) + "\n", encoding="utf-8")
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-f", "concat", "-safe", "0", "-i", str(lst),
            "-t", f"{total_dur:.3f}",
            "-ar", "48000", "-ac", "2", "-b:a", "128k",
            str(out_wav),
        ])
        return out_wav

    bgm_track = build_bed_track("bgm", bgm_dir, available_bgm, work_dir / "_bgm_bed.mp3", "-28dB")
    amb_track = build_bed_track("ambience", amb_dir, available_amb, work_dir / "_amb_bed.mp3", "-31dB")

    # Collect valid spot SFX hits (cap at 36 per part to keep FFmpeg filter graph fast & clean)
    sfx_events: list[tuple[Path, int]] = []
    silence_windows: list[tuple[float, float]] = []
    for s in segs:
        if s.get("pause_before_sec", 0) >= 1.5:
            silence_windows.append((max(0.0, s["start"] - 0.1), s["start"] + s["pause_before_sec"]))
        for stem in s.get("sfx", []):
            if stem.get("is_silence"):
                silence_windows.append((max(0.0, s["start"]), s["start"] + 1.8))
                continue
            cand = sfx_dir / f"{stem['slug']}.mp3"
            if cand.exists() and len(sfx_events) < 36:
                ms = max(0, int((s["start"] + stem.get("offset_sec", 0.0)) * 1000))
                sfx_events.append((cand, ms))

    # Build FFmpeg multi-track mix filter
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(vo_path)]
    idx_counter = 1
    mix_labels = ["[0:a]"]
    fc_parts = []

    # Optional silence-vacuum volume expression on beds
    vac_expr = ""
    if silence_windows:
        conds = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in silence_windows[:12])
        vac_expr = f",volume='if(gt({conds},0),0.02,1.0)':eval=frame"

    if amb_track and amb_track.exists():
        cmd.extend(["-i", str(amb_track)])
        fc_parts.append(f"[{idx_counter}:a]anull{vac_expr}[amb]")
        mix_labels.append("[amb]")
        idx_counter += 1

    if bgm_track and bgm_track.exists():
        cmd.extend(["-i", str(bgm_track)])
        fc_parts.append(f"[{idx_counter}:a]anull{vac_expr}[bgm]")
        mix_labels.append("[bgm]")
        idx_counter += 1

    for sfx_path, delay_ms in sfx_events:
        cmd.extend(["-i", str(sfx_path)])
        lbl = f"[s{idx_counter}]"
        fc_parts.append(f"[{idx_counter}:a]atrim=0:3.2,volume=-15dB,adelay={delay_ms}|{delay_ms}{lbl}")
        mix_labels.append(lbl)
        idx_counter += 1

    fc_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0,"
        f"alimiter=limit=0.95[aout]"
    )
    cmd.extend([
        "-filter_complex", ";".join(fc_parts),
        "-map", "[aout]",
        "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
        str(out_m4a),
    ])
    run_cmd(cmd)


def compile_unit(prod_dir: Path, unit_timing: dict, out_mp4: Path, vertical: bool = False, allow_fallback: bool = False, disable_hud: bool = True, full_bleed: bool = False) -> None:
    part_id = unit_timing["part_id"]
    work_dir = prod_dir / "rendered" / f"_work_{part_id}"
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)

    panels_dir = prod_dir / "assets" / "panels"
    hud_dir = prod_dir / "assets" / "hud"
    fallback_pool = sorted([p for p in panels_dir.glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")])

    # Merge consecutive segments sharing the same panel_id to avoid redundant renders
    visual_blocks: list[dict] = []
    for seg in unit_timing["segments"]:
        use_hud = seg["hud_id"] if not disable_hud else None
        if visual_blocks and visual_blocks[-1]["panel_id"] == seg["panel_id"] and visual_blocks[-1]["hud_id"] == use_hud:
            visual_blocks[-1]["end"] = seg["end"]
            visual_blocks[-1]["duration"] = round(visual_blocks[-1]["end"] - visual_blocks[-1]["start"], 3)
        else:
            visual_blocks.append({
                "panel_id": seg["panel_id"],
                "hud_id": use_hud,
                "start": seg["start"],
                "end": seg["end"],
                "duration": seg["duration"],
            })

    edit_path = prod_dir / "storyboards" / f"{part_id}.json"
    reviewed = edit_path.is_file()
    if reviewed:
        visual_blocks = read_edit(edit_path, unit_timing["duration"], work_dir, vertical)

    # Pre-validate ALL required panel IDs before rendering any FFmpeg frames
    missing_ids = []
    resolved_assets: list[tuple[Path, bool]] = []
    for blk in visual_blocks:
        try:
            if reviewed:
                exact_file = panels_dir / blk["image_filename"]
                if not exact_file.is_file():
                    raise FileNotFoundError(exact_file)
                resolved_assets.append((exact_file, False))
                continue
            resolved_assets.append(find_panel_asset(prod_dir, blk["panel_id"], fallback_pool, allow_fallback=allow_fallback))
        except FileNotFoundError:
            if blk["panel_id"] not in missing_ids:
                missing_ids.append(blk["panel_id"])
    if missing_ids:
        raise FileNotFoundError(f"Missing {len(missing_ids)} required panels for '{part_id}': {missing_ids}")

    clip_files: list[Path] = []
    for idx, (blk, (asset_path, is_vid)) in enumerate(zip(visual_blocks, resolved_assets)):
        hud_png = (hud_dir / f"{blk['hud_id']}.png") if blk["hud_id"] else None
        if reviewed:
            hud_png = blk["edit_hud"]
        clip_out = work_dir / f"seg_{idx:03d}.mp4"
        # Quantize absolute boundaries once to avoid accumulating a frame per cut.
        frames = round(blk["end"] * 30) - round(blk["start"] * 30)
        if frames <= 0:
            continue
        render_clip_segment(prod_dir, asset_path, is_vid, frames / 30, clip_out, vertical, idx,
                            hud_png, work_dir, full_bleed or reviewed, blk.get("masks", ()), reviewed or full_bleed)
        clip_files.append(clip_out)

    # Lossless concat video segments
    vlist = work_dir / "_vlist.txt"
    vlist.write_text("\n".join(f"file '{p.resolve()}'" for p in clip_files) + "\n", encoding="utf-8")
    video_only = work_dir / "_video_only.mp4"
    run_cmd([
        "ffmpeg", "-y", "-v", "error",
        "-f", "concat", "-safe", "0", "-i", str(vlist),
        "-c", "copy", str(video_only),
    ])

    # Build 4-track cinema audio mix
    mixed_audio = work_dir / "_audio_4track.m4a"
    build_4track_audio(prod_dir, unit_timing, mixed_audio, work_dir)

    # Final mux with faststart for YouTube streaming
    run_cmd([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(video_only),
        "-i", str(mixed_audio),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "copy",
        "-movflags", "+faststart",
        str(out_mp4),
    ])
    shutil.rmtree(work_dir, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compile 4-track Reference-Channel YouTube videos.")
    parser.add_argument("story_dir", type=Path)
    parser.add_argument("--parts", default="p01", help="Comma list like 'p01' or 'all'")
    parser.add_argument("--include-short", action="store_true")
    parser.add_argument("--concat-final", action="store_true", help="Concatenate rendered parts into FINAL_VIDEO.mp4")
    parser.add_argument("--allow-fallback", action="store_true", help="Allow reusing random pool panels if exact panel_id is missing (debug only)")
    parser.add_argument("--enable-synthetic-hud", action="store_true", help="Enable synthetic external Pillow bottom HUD overlay cards (disabled by default in favor of diegetic in-art manhwa status screens)")
    parser.add_argument("--full-bleed", action="store_true", help="Keep landscape webtoon panels full-frame")
    args = parser.parse_args()

    prod_dir = args.story_dir.resolve() / "production"
    if free_disk_gb(prod_dir) < 1.2:
        raise RuntimeError(f"Insufficient disk space ({free_disk_gb(prod_dir):.2f} GB free; need >=1.2 GB)")

    ensure_procedural_fallbacks(prod_dir)
    manifest = json.loads((prod_dir / "production_manifest.json").read_text(encoding="utf-8"))
    timings = json.loads((prod_dir / "audio_timings.json").read_text(encoding="utf-8"))
    rendered_dir = prod_dir / "rendered"
    rendered_dir.mkdir(parents=True, exist_ok=True)

    wanted = None if args.parts.lower() == "all" else {t.strip() for t in args.parts.split(",") if t.strip()}
    outputs = []
    disable_hud = not args.enable_synthetic_hud

    if args.include_short and "teaser_short" in timings["units"]:
        short_out = rendered_dir / "TEASER_SHORT.mp4"
        compile_unit(prod_dir, timings["units"]["teaser_short"], short_out, vertical=True, allow_fallback=args.allow_fallback, disable_hud=disable_hud, full_bleed=args.full_bleed)
        outputs.append(str(short_out))

    part_mp4s = []
    for p in manifest["parts"]:
        pid = p["part_id"]
        if wanted is not None and pid not in wanted:
            continue
        if pid not in timings["units"]:
            raise ValueError(f"Missing narration timings for {pid}")
        p_out = rendered_dir / f"{pid}.mp4"
        compile_unit(prod_dir, timings["units"][pid], p_out, vertical=False, allow_fallback=args.allow_fallback, disable_hud=disable_hud, full_bleed=args.full_bleed)
        part_mp4s.append(p_out)
        outputs.append(str(p_out))

    if args.concat_final and len(part_mp4s) > 1:
        clist = rendered_dir / "_final_concat.txt"
        clist.write_text("\n".join(f"file '{p.resolve()}'" for p in part_mp4s) + "\n", encoding="utf-8")
        final_mp4 = rendered_dir / "FINAL_VIDEO.mp4"
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-f", "concat", "-safe", "0", "-i", str(clist),
            "-c", "copy", "-movflags", "+faststart",
            str(final_mp4),
        ])
        clist.unlink(missing_ok=True)
        outputs.append(str(final_mp4))

    print(json.dumps({"status": "ok", "outputs": outputs, "free_disk_gb": round(free_disk_gb(prod_dir), 2)}, indent=2))


if __name__ == "__main__":
    main()
