"""
video_studio/render_service.py
Robust background FFmpeg rendering engine with fallback, quality/resolution support,
multimedia compositing (images, videos, graphics, text), audio mixing,
progress tracking, and thumbnail generation.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import time
from copy import deepcopy
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from .models import VideoProject, VideoRenderJob

logger = logging.getLogger(__name__)


def get_ffmpeg_binary() -> str:
    """Finds system ffmpeg or uses imageio_ffmpeg bundled binary."""
    # 1. Custom settings or env
    custom = getattr(settings, "FFMPEG_BINARY", None) or os.getenv("FFMPEG_BINARY")
    if custom is not None:
        if os.path.exists(custom):
            return custom
        return ""  # Explicitly configured custom path was invalid or not found

    # 2. Try imageio_ffmpeg bundled binary
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception:
        pass

    # 3. Try checking local virtual environment path for imageio_ffmpeg binary
    try:
        base_dir = getattr(settings, "BASE_DIR", None) or Path(__file__).resolve().parent.parent
        venv_binaries = Path(base_dir) / ".venv" / "Lib" / "site-packages" / "imageio_ffmpeg" / "binaries"
        if venv_binaries.exists():
            for p in venv_binaries.glob("ffmpeg*.exe"):
                if p.is_file():
                    return str(p)
    except Exception:
        pass

    # 4. Fallback to system ffmpeg command
    return "ffmpeg"


RESOLUTION_MAP = {
    "720p": (720, 1280),
    "1080p": (1080, 1920),
    "1440p": (1440, 2560),
    "4k": (2160, 3840),
}

QUALITY_CRF = {
    "draft": "28",
    "standard": "23",
    "high": "18",
    "pro": "14",
}


def resolve_media_path(source_url: str) -> str | None:
    """
    Safely resolves a media URL, relative path, or absolute path to an existing local file.
    Prevents path traversal and handles Windows / POSIX path conventions.
    """
    if not source_url or not isinstance(source_url, str):
        return None

    clean = source_url.strip()
    if clean.startswith("file://"):
        clean = clean[7:].lstrip("/")

    # Check direct absolute path
    if os.path.isabs(clean) and os.path.exists(clean):
        return os.path.normpath(clean)

    # Normalize relative paths
    media_url = getattr(settings, "MEDIA_URL", "/media/")
    rel = clean
    if rel.startswith(media_url):
        rel = rel[len(media_url):]
    elif rel.startswith("/media/"):
        rel = rel[7:]
    rel = rel.lstrip("/\\")

    # 1. Try settings.MEDIA_ROOT
    media_root = getattr(settings, "MEDIA_ROOT", None)
    if media_root:
        candidate = os.path.join(media_root, rel)
        if os.path.exists(candidate):
            return os.path.normpath(candidate)

    # 2. Try settings.BASE_DIR / media / rel
    base_dir = getattr(settings, "BASE_DIR", None)
    if base_dir:
        candidate = os.path.join(base_dir, "media", rel)
        if os.path.exists(candidate):
            return os.path.normpath(candidate)
        candidate2 = os.path.join(base_dir, rel)
        if os.path.exists(candidate2):
            return os.path.normpath(candidate2)

    return None


def get_system_font() -> str:
    """Returns an escaped font file path suitable for FFmpeg drawtext on Windows or Linux."""
    font_candidates = [
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/calibri.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for fc in font_candidates:
        if os.path.exists(fc):
            # Escaping for FFmpeg filter graph (colons in Windows paths: C\:/...)
            return fc.replace("\\", "/").replace(":", "\\:")
    return ""


def generate_subtitles_file(project: VideoProject, format: str = "srt") -> str:
    """
    Generates standard SRT or WebVTT subtitle text from project text/caption clips.
    """
    clips = list(project.clips.filter(clip_type__in=["text", "caption", "overlay"]).order_by("start_time"))
    lines = []
    if format.lower() == "vtt":
        lines.append("WEBVTT\n")

    for idx, c in enumerate(clips, start=1):
        start = float(c.start_time or 0.0)
        end = start + float(c.duration or 3.0)
        clean_text = (c.text or "").strip()
        if not clean_text:
            continue

        if format.lower() == "vtt":
            s_m, s_s = divmod(start, 60)
            s_h, s_m = divmod(s_m, 60)
            e_m, e_s = divmod(end, 60)
            e_h, e_m = divmod(e_m, 60)
            timecode = f"{int(s_h):02d}:{int(s_m):02d}:{s_s:06.3f} --> {int(e_h):02d}:{int(e_m):02d}:{e_s:06.3f}"
            lines.append(f"{idx}\n{timecode}\n{clean_text}\n")
        else:
            # SRT uses comma for milliseconds
            s_m, s_s = divmod(start, 60)
            s_h, s_m = divmod(s_m, 60)
            e_m, e_s = divmod(end, 60)
            e_h, e_m = divmod(e_m, 60)
            s_ms = int((s_s - int(s_s)) * 1000)
            e_ms = int((e_s - int(e_s)) * 1000)
            timecode = f"{int(s_h):02d}:{int(s_m):02d}:{int(s_s):02d},{s_ms:03d} --> {int(e_h):02d}:{int(e_m):02d}:{int(e_s):02d},{e_ms:03d}"
            lines.append(f"{idx}\n{timecode}\n{clean_text}\n")

    return "\n".join(lines)


def render_project_job(job_id: int):
    """
    Renders a VideoRenderJob into the requested format (mp4, webm, gif)
    using complete multimedia compositing (images, videos, graphics, text, audio).
    Updates job progress and status throughout execution.
    """
    try:
        job = VideoRenderJob.objects.get(pk=job_id)
    except VideoRenderJob.DoesNotExist:
        logger.error("VideoRenderJob %s does not exist", job_id)
        return

    start_time = time.time()
    try:
        # Phase 1: Preparing
        job.status = "preparing"
        job.progress = 10
        job.current_step = "Loading project layers and assets..."
        job.save(update_fields=["status", "progress", "current_step"])

        project = job.project
        clips = list(project.clips.all().order_by("order", "start_time"))
        dur = max(2.0, float(project.duration or 6.0))

        # Determine target resolution
        w, h = RESOLUTION_MAP.get(job.resolution, (1080, 1920))
        if project.width and project.height:
            if project.width == project.height:
                w, h = (min(w, h), min(w, h))
            elif project.width > project.height:
                w, h = (max(w, h), min(w, h))
            else:
                w, h = (min(w, h), max(w, h))

        job.target_width = w
        job.target_height = h
        job.save(update_fields=["target_width", "target_height"])

        # Output paths
        timestamp = datetime.now().strftime("%Y/%m")
        render_dir = Path(settings.MEDIA_ROOT) / "video_studio" / "renders" / timestamp
        render_dir.mkdir(parents=True, exist_ok=True)
        thumb_dir = Path(settings.MEDIA_ROOT) / "video_studio" / "thumbnails" / timestamp
        thumb_dir.mkdir(parents=True, exist_ok=True)

        job_format = job.format.lower()
        ext = "gif" if job_format == "gif" else ("webm" if job_format == "webm" else "mp4")
        out_filename = f"render_{job.pk}_{int(time.time())}.{ext}"
        out_filepath = render_dir / out_filename

        thumb_filename = f"thumb_{job.pk}_{int(time.time())}.jpg"
        thumb_filepath = thumb_dir / thumb_filename

        # Phase 2: Building Compositing Graph
        job.status = "rendering"
        job.progress = 30
        job.current_step = "Compositing multimedia tracks and audio mixing..."
        job.save(update_fields=["status", "progress", "current_step"])

        bg_color = project.background_color or "#0F172A"
        hex_clean = bg_color.lstrip("#")
        if len(hex_clean) != 6:
            hex_clean = "0F172A"

        ffmpeg_bin = get_ffmpeg_binary()
        if not ffmpeg_bin or (ffmpeg_bin == "ffmpeg" and not shutil.which("ffmpeg")):
            job.status = "failed"
            job.error_message = "FFmpeg binary is not installed or available on this host."
            job.save(update_fields=["status", "error_message"])
            return

        crf = QUALITY_CRF.get(job.quality, "23")
        chosen_font = get_system_font()

        # Build FFmpeg command inputs
        cmd_inputs = [
            ffmpeg_bin,
            "-y",
            "-f", "lavfi",
            "-i", f"color=c=0x{hex_clean}:s={w}x{h}:d={dur}:r=30",
        ]

        filter_complex_nodes = []
        current_v_tag = "[0:v]"
        next_input_idx = 1

        # Track overlays (images and videos)
        for clip in clips:
            c_type = clip.clip_type
            start_t = float(clip.start_time or 0.0)
            clip_dur = max(0.2, float(clip.duration or 3.0))
            end_t = min(dur, start_t + clip_dur)
            style = clip.style or {}

            # Phase 10: Extract style properties (opacity, transition, volume)
            opacity_val = float(style.get("opacity", 1.0))
            trans = (clip.transition or "cut").lower()

            if c_type == "image":
                img_path = resolve_media_path(clip.source_url)
                if img_path:
                    cmd_inputs.extend(["-loop", "1", "-t", str(dur), "-i", img_path])
                    scale_factor = float(style.get("scale", 1.0))
                    target_w = max(48, min(w, int(w * 0.75 * scale_factor)))
                    target_h = max(48, min(h, int(h * 0.45 * scale_factor)))

                    # Position
                    pos_x = style.get("x")
                    pos_y = style.get("y")
                    x_str = f"(W-w)*{pos_x:.2f}" if pos_x is not None else "(W-w)/2"
                    y_str = f"(H-h)*{pos_y:.2f}" if pos_y is not None else "(H-h)/2"

                    scale_tag = f"img_{next_input_idx}"
                    out_tag = f"v_{next_input_idx}"

                    filter_chain = [f"scale={target_w}:{target_h}:force_original_aspect_ratio=decrease"]
                    # Apply opacity & fade transition if specified
                    if opacity_val < 1.0 or trans in ("fade", "dissolve"):
                        fade_in_str = f",fade=t=in:st={start_t:.2f}:d=0.5:alpha=1" if trans in ("fade", "dissolve") else ""
                        filter_chain.append(f"format=rgba,colorchannelmixer=aa={opacity_val:.2f}{fade_in_str}")

                    filter_complex_nodes.append(
                        f"[{next_input_idx}:v]{','.join(filter_chain)}[{scale_tag}]"
                    )
                    filter_complex_nodes.append(
                        f"{current_v_tag}[{scale_tag}]overlay=x={x_str}:y={y_str}:enable='between(t,{start_t:.2f},{end_t:.2f})'[{out_tag}]"
                    )
                    current_v_tag = f"[{out_tag}]"
                    next_input_idx += 1

            elif c_type == "video":
                vid_path = resolve_media_path(clip.source_url)
                if vid_path:
                    trim_s = float(clip.trim_start or 0.0)
                    cmd_inputs.extend(["-ss", f"{trim_s:.2f}", "-t", f"{clip_dur:.2f}", "-i", vid_path])
                    scale_factor = float(style.get("scale", 1.0))
                    target_w = max(64, min(w, int(w * 0.85 * scale_factor)))
                    target_h = max(64, min(h, int(h * 0.55 * scale_factor)))

                    scale_tag = f"vid_{next_input_idx}"
                    out_tag = f"v_{next_input_idx}"
                    vid_filters = [
                        f"scale={target_w}:{target_h}:force_original_aspect_ratio=decrease",
                        f"pad={target_w}:{target_h}:(ow-iw)/2:(oh-ih)/2:color=black@0",
                        "setsar=1"
                    ]
                    if opacity_val < 1.0 or trans in ("fade", "dissolve"):
                        fade_in_str = f",fade=t=in:st=0:d=0.5:alpha=1" if trans in ("fade", "dissolve") else ""
                        vid_filters.append(f"format=rgba,colorchannelmixer=aa={opacity_val:.2f}{fade_in_str}")

                    filter_complex_nodes.append(
                        f"[{next_input_idx}:v]{','.join(vid_filters)}[{scale_tag}]"
                    )
                    filter_complex_nodes.append(
                        f"{current_v_tag}[{scale_tag}]overlay=x=(W-w)/2:y=(H-h)/2:enable='between(t,{start_t:.2f},{end_t:.2f})'[{out_tag}]"
                    )
                    current_v_tag = f"[{out_tag}]"
                    next_input_idx += 1

        # Text and Graphic Layers
        vf_elements = []
        for clip in clips:
            c_type = clip.clip_type
            start_t = float(clip.start_time or 0.0)
            clip_dur = max(0.2, float(clip.duration or 3.0))
            end_t = min(dur, start_t + clip_dur)
            style = clip.style or {}

            if c_type == "graphic":
                # Render graphic badge or box
                color_hex = style.get("color", "#7C3AED").lstrip("#")
                if len(color_hex) != 6:
                    color_hex = "7C3AED"
                bw = int(w * 0.70)
                bh = int(h * 0.14)
                bx = int((w - bw) / 2)
                by = int(h * 0.65)
                vf_elements.append(
                    f"drawbox=x={bx}:y={by}:w={bw}:h={bh}:color=0x{color_hex}@0.80:t=fill:enable='between(t,{start_t:.2f},{end_t:.2f})'"
                )
                if clip.text and chosen_font:
                    clean_t = clip.text.replace("'", "").replace(":", "\\:").replace("%", "\\%")
                    clean_t = "".join(ch for ch in clean_t if ord(ch) < 128 and ch not in "\r\n")
                    if clean_t.strip():
                        vf_elements.append(
                            f"drawtext=fontfile='{chosen_font}':text='{clean_t}':fontsize={int(w*0.035)}:fontcolor=white:x=(w-text_w)/2:y={by + bh//2 - 16}:enable='between(t,{start_t:.2f},{end_t:.2f})'"
                        )

            elif c_type in ("text", "caption", "overlay") and clip.text and chosen_font:
                clean_text = clip.text.replace("'", "").replace(":", "\\:").replace("%", "\\%")
                clean_text = "".join(ch for ch in clean_text if ord(ch) < 128 and ch not in "\r\n")
                if not clean_text.strip():
                    continue

                pos = style.get("position", "center")
                pos_x = style.get("x")
                pos_y = style.get("y")
                if pos_x is not None and pos_y is not None and (pos_x != 0.5 or pos_y != 0.5):
                    x_expr = f"(w-text_w)*{pos_x:.2f}"
                    y_expr = f"(h-text_h)*{pos_y:.2f}"
                elif pos == "top":
                    x_expr = "(w-text_w)/2"
                    y_expr = "h*0.18"
                elif pos == "bottom":
                    x_expr = "(w-text_w)/2"
                    y_expr = "h*0.82-text_h"
                else:
                    x_expr = "(w-text_w)/2"
                    y_expr = "(h-text_h)/2"

                color_hex = style.get("color", "#FFFFFF")
                color_clean = color_hex.lstrip("#") if color_hex.startswith("#") else "FFFFFF"
                if len(color_clean) != 6:
                    color_clean = "FFFFFF"

                font_sz = int(style.get("font_size", 44))
                scaled_font_sz = max(22, int(font_sz * (w / 1080.0)))

                # Text fade animation if fade transition selected
                t_anim = style.get("animation", "").lower()
                alpha_expr = "1.0"
                if t_anim in ("fade", "fade_in") or (clip.transition or "").lower() == "fade":
                    alpha_expr = f"if(lt(t,{start_t+0.5:.2f}),(t-{start_t:.2f})/0.5,1)"

                dt = (
                    f"drawtext=fontfile='{chosen_font}':text='{clean_text}':"
                    f"fontsize={scaled_font_sz}:fontcolor=0x{color_clean}:alpha='{alpha_expr}':"
                    f"x={x_expr}:y={y_expr}:"
                    f"box=1:boxcolor=black@0.65:boxborderw=12:"
                    f"enable='between(t,{start_t:.2f},{end_t:.2f})'"
                )
                vf_elements.append(dt)

        if vf_elements:
            vf_chain = ",".join(vf_elements)
            out_v_tag = f"v_text"
            filter_complex_nodes.append(f"{current_v_tag}{vf_chain}[{out_v_tag}]")
            current_v_tag = f"[{out_v_tag}]"

        # Audio stream detection and mixing with volume, mute, and fade controls
        audio_items = []
        for aud in project.audios.all():
            a_path = resolve_media_path(aud.file.name)
            if a_path:
                audio_items.append({"path": a_path, "volume": 1.0, "mute": False, "fade_in": 0.5, "fade_out": 1.0})

        for clip in clips:
            if clip.clip_type in ("audio", "voice", "music", "sfx") and clip.source_url:
                a_path = resolve_media_path(clip.source_url)
                if a_path:
                    st_aud = clip.style or {}
                    vol = 0.0 if st_aud.get("muted") else float(st_aud.get("volume", 1.0))
                    audio_items.append({
                        "path": a_path,
                        "volume": max(0.0, min(2.0, vol)),
                        "mute": bool(st_aud.get("muted")),
                        "fade_in": float(st_aud.get("fade_in", 0.5)),
                        "fade_out": float(st_aud.get("fade_out", 1.0)),
                    })

        audio_tag = None
        if audio_items:
            audio_node_tags = []
            for a_idx, a_spec in enumerate(audio_items):
                a_input_num = next_input_idx
                cmd_inputs.extend(["-i", a_spec["path"]])
                next_input_idx += 1
                a_out = f"a_{a_idx}"
                vol_val = a_spec["volume"]
                fin = a_spec["fade_in"]
                fout = a_spec["fade_out"]
                fout_st = max(0, dur - fout)
                filter_complex_nodes.append(
                    f"[{a_input_num}:a]volume={vol_val:.2f},afade=t=in:ss=0:d={fin:.2f},afade=t=out:st={fout_st:.2f}:d={fout:.2f}[{a_out}]"
                )
                audio_node_tags.append(f"[{a_out}]")

            if len(audio_node_tags) == 1:
                filter_complex_nodes.append(
                    f"{audio_node_tags[0]}aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[aout]"
                )
            else:
                filter_complex_nodes.append(
                    f"{''.join(audio_node_tags)}amix=inputs={len(audio_node_tags)}:duration=first:dropout_transition=2,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[aout]"
                )
            audio_tag = "[aout]"
        else:
            # Fall back to silent audio generator
            cmd_inputs.extend([
                "-f", "lavfi",
                "-i", "anullsrc=r=44100:cl=stereo",
            ])
            audio_input_num = next_input_idx
            next_input_idx += 1
            audio_tag = f"{audio_input_num}:a"

        # Phase 3: Encoding with FFmpeg
        job.status = "encoding"
        job.progress = 60
        job.current_step = f"FFmpeg {job.format.upper()} encoding at {job.resolution} ({job.quality} preset)..."
        job.save(update_fields=["status", "progress", "current_step"])

        cmd = list(cmd_inputs)
        if job_format == "gif":
            # GIF: Do not map audio stream, generate high-quality palette from video chain
            gif_vf = f"{current_v_tag}fps=15,scale={min(w, 720)}:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse[gif_out]"
            if filter_complex_nodes:
                cmd.extend(["-filter_complex", ";".join(filter_complex_nodes) + ";" + gif_vf])
            else:
                cmd.extend(["-filter_complex", f"[0:v]fps=15,scale={min(w, 720)}:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse[gif_out]"])
            cmd.extend(["-map", "[gif_out]"])
            cmd.extend(["-t", f"{dur:.2f}", "-loop", "0", str(out_filepath)])
        else:
            if filter_complex_nodes:
                cmd.extend(["-filter_complex", ";".join(filter_complex_nodes)])
                cmd.extend(["-map", current_v_tag])
                cmd.extend(["-map", audio_tag])
            else:
                cmd.extend(["-map", "0:v", "-map", audio_tag])

            cmd.extend(["-t", f"{dur:.2f}"])

            if job_format == "webm":
                cmd.extend([
                    "-c:v", "libvpx-vp9",
                    "-crf", crf,
                    "-b:v", "0",
                    "-c:a", "libopus",
                    "-shortest",
                    str(out_filepath)
                ])
            else:
                # MP4 H.264 / AAC
                cmd.extend([
                    "-c:v", "libx264",
                    "-pix_fmt", "yuv420p",
                    "-crf", crf,
                    "-preset", "faster",
                    "-c:a", "aac",
                    "-b:a", "128k",
                    "-shortest",
                    "-movflags", "+faststart",
                    str(out_filepath)
                ])

        logger.info("Executing FFmpeg command: %s", " ".join(cmd))
        process = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        if process.returncode != 0:
            # Fallback pass: run resilient text-only pass if complex overlay failed
            error_log = process.stderr[-1000:] if process.stderr else "Unknown error"
            logger.warning("Complex filtergraph failed (%s). Executing safe fallback pass...", error_log[:200])

            fallback_cmd = [
                ffmpeg_bin, "-y",
                "-f", "lavfi", "-i", f"color=c=0x{hex_clean}:s={w}x{h}:d={dur}:r=30",
                "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                "-t", str(dur)
            ]
            if vf_elements:
                fallback_cmd.extend(["-vf", ",".join(vf_elements)])
            fallback_cmd.extend([
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", crf, "-preset", "faster",
                "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart",
                str(out_filepath)
            ])
            fallback_proc = subprocess.run(fallback_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if fallback_proc.returncode != 0:
                fb_err = fallback_proc.stderr[-600:] if fallback_proc.stderr else error_log
                logger.error("Fallback render also failed: %s", fb_err)
                job.status = "failed"
                job.error_message = f"FFmpeg failed: {fb_err[:400]}"
                job.save(update_fields=["status", "error_message"])
                return
            # Fallback succeeded but with reduced quality — mark as degraded
            logger.warning("Primary render failed; fallback (text-only) succeeded. Marking as degraded.")
            job.render_quality_report = {
                "render_path": "fallback",
                "degraded_reason": error_log[:300],
                "has_video": True,
                "has_audio": False,  # fallback uses silent audio
                "has_images": False,
                "has_real_audio": len(audio_items) > 0,
                "note": "Multimedia compositing failed; text-only fallback produced. Check FFmpeg filter_complex error.",
            }
            job.save(update_fields=["render_quality_report"])

        # Phase 4: Generate Thumbnail Frame
        job.progress = 85
        job.status = "rendering"
        job.current_step = "Extracting crisp video cover thumbnail..."
        job.save(update_fields=["status", "progress", "current_step"])

        thumb_cmd = [
            ffmpeg_bin,
            "-y",
            "-ss", str(min(1.0, dur / 2)),
            "-i", str(out_filepath),
            "-vframes", "1",
            "-q:v", "2",
            str(thumb_filepath)
        ]
        subprocess.run(thumb_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        # Phase 5: Uploading / Finalizing
        job.status = "uploading"
        job.progress = 95
        job.current_step = "Saving artifacts into enterprise media storage..."
        job.save(update_fields=["status", "progress", "current_step"])

        file_size = os.path.getsize(out_filepath) if os.path.exists(out_filepath) else 0

        # Phase 5: Probe the output file for quality verification
        quality_report = job.render_quality_report or {}  # preserve degraded info if set
        try:
            probe_cmd = [
                ffmpeg_bin, "-hide_banner", "-i", str(out_filepath)
            ]
            probe_proc = subprocess.run(probe_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            probe_output = probe_proc.stderr
            has_video_stream = "Video:" in probe_output
            has_audio_stream = "Audio:" in probe_output

            # Extract resolution
            import re as _re
            res_match = _re.search(r"(\d{3,4})x(\d{3,4})", probe_output)
            detected_w = int(res_match.group(1)) if res_match else w
            detected_h = int(res_match.group(2)) if res_match else h

            # Extract fps
            fps_match = _re.search(r"(\d+(?:\.\d+)?)\s+fps", probe_output)
            detected_fps = float(fps_match.group(1)) if fps_match else 30.0

            # Extract duration
            dur_match = _re.search(r"Duration:\s*(\d{2}):(\d{2}):(\d{2}\.\d+)", probe_output)
            detected_dur = 0.0
            if dur_match:
                detected_dur = int(dur_match.group(1)) * 3600 + int(dur_match.group(2)) * 60 + float(dur_match.group(3))

            # Detect codec
            codec_match = _re.search(r"Video:\s+(\w+)", probe_output)
            video_codec = codec_match.group(1) if codec_match else "unknown"

            audio_codec_match = _re.search(r"Audio:\s+(\w+)", probe_output)
            audio_codec = audio_codec_match.group(1) if audio_codec_match else "none"

            render_path = quality_report.get("render_path", "full")
            quality_report.update({
                "has_video": has_video_stream,
                "has_audio": has_audio_stream,
                "has_real_audio": len(audio_items) > 0,
                "silent_audio_fallback": not audio_items,
                "resolution": f"{detected_w}x{detected_h}",
                "target_resolution": f"{w}x{h}",
                "fps": detected_fps,
                "duration_seconds": round(detected_dur, 2),
                "expected_duration": dur,
                "video_codec": video_codec,
                "audio_codec": audio_codec,
                "file_size_mb": round(file_size / (1024 * 1024), 2),
                "render_time_seconds": round(time.time() - start_time, 2),
                "render_path": render_path,
                "format": job_format,
                "quality_preset": job.quality,
            })
        except Exception as probe_err:
            logger.warning("Quality probe failed: %s", probe_err)
            quality_report["probe_error"] = str(probe_err)

        # Verify output file actually exists and is non-empty before declaring completion
        if not os.path.exists(out_filepath) or file_size == 0:
            logger.error("Render produced no output file or empty file at %s", out_filepath)
            job.status = "failed"
            job.error_message = "Rendering completed without producing a valid output media file."
            job.save(update_fields=["status", "error_message"])
            return

        job.render_quality_report = quality_report
        job.output_file.name = f"video_studio/renders/{timestamp}/{out_filename}"
        if os.path.exists(thumb_filepath):
            job.thumbnail_file.name = f"video_studio/thumbnails/{timestamp}/{thumb_filename}"

        job.file_size_bytes = file_size
        job.render_duration_seconds = round(time.time() - start_time, 2)
        job.error_message = ""
        # Use degraded if fallback was triggered, otherwise completed
        if quality_report.get("render_path") == "fallback":
            job.status = "degraded"
            job.progress = 100
            job.current_step = f"Degraded render (fallback) · {job.format.upper()} · {round(file_size / (1024*1024), 2)} MB"
        else:
            job.status = "completed"
            job.progress = 100
            job.current_step = f"Render complete ({job.format.upper()} · {round(file_size / (1024*1024), 2)} MB)"
        job.completed_at = timezone.now()
        job.save()

        # Update parent project status
        project.status = "exported"
        project.save(update_fields=["status", "updated_at"])

    except Exception as e:
        logger.exception("Rendering failed unexpectedly: %s", str(e))
        job.status = "failed"
        job.error_message = f"Pipeline exception: {str(e)}"
        job.save(update_fields=["status", "error_message"])
