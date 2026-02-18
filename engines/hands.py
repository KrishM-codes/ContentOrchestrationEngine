"""
engines/hands.py — The Hands Engine (Video Assembly).

Takes images + audio and assembles a cinematic YouTube Shorts MP4 using
moviepy.  Applies several subtle, Stoic-themed visual effects:

  1. Ken Burns (slow zoom)
  2. Drift Pan (gentle horizontal/vertical drift)
  3. Vignette overlay (dark edges → moody focus)
  4. Film-grain / noise layer
  5. Subtle breathe (pulsing brightness)
  6. Cross-fade transitions
  7. Burned-in captions with fade-in/out & text shadow
  8. Darken color-grade for white-text contrast
"""

from __future__ import annotations

import json
import logging
import math
import random
import textwrap
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import config
from database import Video, Status, get_session

logger = logging.getLogger(__name__)

# ── Lazy imports for moviepy (heavy) ──────────────────
_mp = None

def _moviepy():
    global _mp
    if _mp is None:
        import moviepy as mp
        _mp = mp
    return _mp


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Image preparation helpers
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _center_crop_resize(img_path: Path, w: int, h: int) -> np.ndarray:
    """Open image, center-crop to target aspect, resize to (w, h)."""
    img = Image.open(img_path).convert("RGB")
    iw, ih = img.size
    target_ratio = w / h
    current_ratio = iw / ih

    if current_ratio > target_ratio:
        # wider than needed → crop sides
        new_w = int(ih * target_ratio)
        left = (iw - new_w) // 2
        img = img.crop((left, 0, left + new_w, ih))
    else:
        # taller than needed → crop top/bottom
        new_h = int(iw / target_ratio)
        top = (ih - new_h) // 2
        img = img.crop((0, top, iw, top + new_h))

    img = img.resize((w, h), Image.LANCZOS)
    return np.array(img)


def _create_vignette(w: int, h: int, strength: float = 0.55) -> np.ndarray:
    """
    Generate a radial vignette mask (0-1 float array, shape h×w×3).
    Black at edges, transparent at centre.
    """
    Y, X = np.ogrid[:h, :w]
    cx, cy = w / 2, h / 2
    # Normalised distance from centre (0→1 at corners)
    dist = np.sqrt(((X - cx) / cx) ** 2 + ((Y - cy) / cy) ** 2)
    dist = np.clip(dist, 0, 1)
    # Smooth falloff
    mask = 1.0 - (dist ** 1.5) * strength
    return np.stack([mask, mask, mask], axis=-1).astype(np.float32)


def _create_grain_frame(w: int, h: int, intensity: float = 12.0) -> np.ndarray:
    """Single frame of film-grain noise (uint8, h×w×3)."""
    noise = np.random.normal(0, intensity, (h, w, 3)).astype(np.float32)
    return noise


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Per-frame effect functions
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _apply_ken_burns(frame: np.ndarray, t: float, duration: float,
                     zoom_start: float, zoom_end: float,
                     pan_x: float, pan_y: float) -> np.ndarray:
    """
    Zoom + pan over time.
    *pan_x*, *pan_y* are fractional drift direction (-1 to 1).
    """
    h, w = frame.shape[:2]
    progress = t / max(duration, 0.001)

    scale = zoom_start + (zoom_end - zoom_start) * progress
    new_w, new_h = int(w * scale), int(h * scale)

    img = Image.fromarray(frame).resize((new_w, new_h), Image.LANCZOS)

    # Centre crop back to original size, with drift
    max_dx = (new_w - w) // 2
    max_dy = (new_h - h) // 2
    dx = int(max_dx * pan_x * progress)
    dy = int(max_dy * pan_y * progress)
    cx = (new_w - w) // 2 + dx
    cy = (new_h - h) // 2 + dy
    cx = max(0, min(cx, new_w - w))
    cy = max(0, min(cy, new_h - h))

    cropped = np.array(img)[cy : cy + h, cx : cx + w]
    return cropped


def _apply_breathe(frame: np.ndarray, t: float,
                   amplitude: float = 0.03, freq: float = 0.25) -> np.ndarray:
    """Subtle pulsing brightness — like the image is breathing."""
    factor = 1.0 + amplitude * math.sin(2 * math.pi * freq * t)
    result = np.clip(frame.astype(np.float32) * factor, 0, 255)
    return result.astype(np.uint8)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Font loading helpers
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

WORDS_PER_KARAOKE_LINE = 4
_font_cache: dict[tuple, ImageFont.FreeTypeFont] = {}


def _get_system_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Load a font with comprehensive Windows + cross-platform fallbacks."""
    key = (size, bold)
    if key in _font_cache:
        return _font_cache[key]
    win_paths = (
        [r"C:\Windows\Fonts\Georgiab.ttf", r"C:\Windows\Fonts\arialbd.ttf",
         r"C:\Windows\Fonts\calibrib.ttf", r"C:\Windows\Fonts\trebucbd.ttf"]
        if bold else
        [r"C:\Windows\Fonts\Georgia.ttf",  r"C:\Windows\Fonts\arial.ttf",
         r"C:\Windows\Fonts\calibri.ttf",  r"C:\Windows\Fonts\trebuc.ttf"]
    )
    name_fallbacks = (
        ["Georgia Bold", "Arial Bold", "Helvetica Bold"]
        if bold else
        ["Georgia", "Arial", "Helvetica"]
    )
    for path in win_paths + name_fallbacks:
        try:
            font = ImageFont.truetype(path, size)
            _font_cache[key] = font
            return font
        except (OSError, IOError):
            continue
    font = ImageFont.load_default()
    _font_cache[key] = font
    return font


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Word-level timestamps (faster-whisper)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _get_word_timestamps(audio_path: Path) -> list[dict]:
    """
    Run faster-whisper on the WAV to extract word-level timestamps.
    Results are cached as <audio>.timestamps.json beside the file.
    """
    cache = audio_path.with_suffix(".timestamps.json")
    if cache.exists():
        logger.info("Loading cached word timestamps.")
        return json.loads(cache.read_text())
    try:
        from faster_whisper import WhisperModel
        logger.info("Running Whisper word alignment …")
        model = WhisperModel("base", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(str(audio_path), word_timestamps=True)
        words = []
        for seg in segments:
            if seg.words:
                for w in seg.words:
                    clean = w.word.strip(" ,;:—–-")
                    if clean:
                        words.append({"word": clean, "start": w.start, "end": w.end})
        cache.write_text(json.dumps(words, indent=2))
        logger.info("Whisper aligned %d words.", len(words))
        return words
    except ImportError:
        logger.warning("faster-whisper not installed — word sync disabled.")
        return []
    except Exception as exc:
        logger.warning("Whisper failed (%s) — word sync disabled.", exc)
        return []


def _build_karaoke_lines(
    words: list[dict],
    words_per_line: int = WORDS_PER_KARAOKE_LINE,
) -> list[dict]:
    """Group word timestamps into captionable lines of N words."""
    if not words:
        return []
    lines = []
    for i in range(0, len(words), words_per_line):
        chunk = words[i : i + words_per_line]
        lines.append({"words": chunk, "start": chunk[0]["start"], "end": chunk[-1]["end"]})
    return lines


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Caption / karaoke rendering
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _render_full_caption_overlay(
    w: int,
    h: int,
    karaoke_lines: list[dict],
    quote_text: str,
    t: float,
) -> np.ndarray:
    """
    Render complete caption overlay for timestamp *t*.

    TOP    — small warm-ivory Stoic quote, fixed for entire video duration.
    BOTTOM — karaoke line (4 words), active word highlighted in amber/gold.

    Returns RGBA uint8 array (h, w, 4).
    """
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw   = ImageDraw.Draw(canvas)

    # ── TOP: Fixed quote ─────────────────────────────────────────
    q_font = _get_system_font(40, bold=False)
    q_wrap = textwrap.wrap(f'"{quote_text}"', width=36)
    for i, line in enumerate(q_wrap[:3]):
        bbox = q_font.getbbox(line)
        tw   = bbox[2] - bbox[0]
        tx   = (w - tw) // 2
        ty   = 58 + i * 52
        draw.text((tx + 2, ty + 2), line, font=q_font, fill=(0, 0, 0, 160))       # shadow
        draw.text((tx, ty),         line, font=q_font, fill=(240, 228, 196, 210))  # ivory

    # ── BOTTOM: Karaoke line ──────────────────────────────────────
    if not karaoke_lines:
        return np.array(canvas)

    # Find the line active at time t
    active_line = None
    for line in karaoke_lines:
        if line["start"] - 0.15 <= t <= line["end"] + 0.4:
            active_line = line
            break
    if active_line is None:                        # show next upcoming line
        for line in karaoke_lines:
            if line["start"] > t:
                active_line = line
                break
    if active_line is None:
        return np.array(canvas)

    SPACE_PX = 18
    k_reg    = _get_system_font(76, bold=False)
    k_bold   = _get_system_font(82, bold=True)

    # Build per-word colors + fonts
    word_layout: list[dict] = []
    for wd in active_line["words"]:
        is_active = wd["start"] - 0.08 <= t <= wd["end"] + 0.08
        is_past   = wd["end"]   < t - 0.08
        if is_active:
            color, font = (255, 210, 40, 255),   k_bold   # amber/gold highlight
        elif is_past:
            color, font = (200, 200, 200, 220),  k_reg    # grey — already spoken
        else:
            color, font = (255, 255, 255, 255),  k_reg    # white — upcoming
        bbox = font.getbbox(wd["word"])
        word_layout.append({"word": wd["word"], "color": color, "font": font,
                             "w": bbox[2] - bbox[0], "h": bbox[3] - bbox[1]})

    total_w = sum(itm["w"] for itm in word_layout) + SPACE_PX * max(0, len(word_layout) - 1)

    # Scale down if line is too wide
    max_w = int(w * 0.88)
    if total_w > max_w and word_layout:
        scale   = max_w / total_w
        k_reg   = _get_system_font(max(40, int(76 * scale)), bold=False)
        k_bold  = _get_system_font(max(42, int(82 * scale)), bold=True)
        for itm in word_layout:
            itm["font"] = k_bold if itm["color"][1] < 220 else k_reg   # amber → bold
            bbox = itm["font"].getbbox(itm["word"])
            itm["w"] = bbox[2] - bbox[0]
            itm["h"] = bbox[3] - bbox[1]
        total_w = sum(itm["w"] for itm in word_layout) + SPACE_PX * max(0, len(word_layout) - 1)

    x     = (w - total_w) // 2
    y_pos = int(h * 0.76)

    for itm in word_layout:
        word  = itm["word"]
        color = itm["color"]
        font  = itm["font"]
        # Thick stroke / outline
        for ox in range(-3, 4):
            for oy in range(-3, 4):
                if ox == 0 and oy == 0:
                    continue
                draw.text((x + ox, y_pos + oy), word, font=font, fill=(0, 0, 0, 210))
        draw.text((x, y_pos), word, font=font, fill=color)
        x += itm["w"] + SPACE_PX

    return np.array(canvas)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Procedural ambient music generator
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _generate_ambient_music(out_path: Path, duration: float = 120.0, sr: int = 44100) -> None:
    """
    Synthesise a dark C-minor ambient drone (Stoic / philosophical mood).
    Uses numpy + scipy only — no external assets required.
    """
    import soundfile as sf
    from scipy.signal import butter, sosfilt

    t     = np.linspace(0, duration, int(duration * sr), dtype=np.float32)
    audio = np.zeros_like(t)

    # C-minor tonal bed: C2 (root) · G2 (5th) · Eb2 (minor 3rd) · Bb1 (min 7th)
    notes = [(65.41, 0.42), (98.00, 0.26), (77.78, 0.22), (58.27, 0.14)]
    for freq, amp in notes:
        audio += amp       * np.sin(2 * np.pi * freq       * t)
        audio += amp * 0.4 * np.sin(2 * np.pi * freq * 2.0 * t)
        audio += amp * 0.2 * np.sin(2 * np.pi * freq * 3.0 * t)
        audio += amp * 0.1 * np.sin(2 * np.pi * freq * 4.0 * t)

    # Slow tremolo-breathe (0.06 Hz)
    audio *= 0.78 + 0.22 * np.sin(2 * np.pi * 0.06 * t)

    # Soft low-pass pad filter (≤ 650 Hz)
    sos   = butter(6, 650.0 / (sr / 2.0), btype="low", output="sos")
    audio = sosfilt(sos, audio).astype(np.float32)

    # Fade in + out (8 s each)
    fade = int(8 * sr)
    audio[:fade]  *= np.linspace(0.0, 1.0, fade)
    audio[-fade:] *= np.linspace(1.0, 0.0, fade)

    peak = np.max(np.abs(audio))
    if peak > 0:
        audio = audio / peak * 0.85

    sf.write(str(out_path), audio, sr)
    logger.info("Ambient drone generated → %s", out_path.name)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Main assembly class
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class HandsEngine:
    """Assembles the final YouTube Shorts MP4."""

    def __init__(self):
        pass

    # ── build a single image clip ──────────────────────
    def _make_scene_clip(
        self,
        img_array: np.ndarray,
        duration: float,
        karaoke_lines: list[dict],
        quote_text: str,
        time_offset: float = 0.0,
        zoom_start: float = 1.0,
        zoom_end: float = 1.12,
        pan_x: float = 0.0,
        pan_y: float = 0.0,
    ):
        """
        Wrap a static image into a moviepy VideoClip with:
          - Ken Burns zoom + drift pan
          - Breathe pulsation
          - Darken grade + vignette
          - Film-grain (screen blend, intensity 22 — visibly textured)
          - Karaoke captions baked via PIL alpha_composite
        """
        mp   = _moviepy()
        W, H = config.VIDEO_WIDTH, config.VIDEO_HEIGHT
        vignette = _create_vignette(W, H)

        def make_frame(t: float) -> np.ndarray:
            frame = img_array.copy()

            # 1) Ken Burns
            frame = _apply_ken_burns(frame, t, duration, zoom_start, zoom_end, pan_x, pan_y)

            # 2) Breathe pulsation
            frame = _apply_breathe(frame, t, amplitude=0.025, freq=0.2)

            # 3) Darken colour grade
            frame = np.clip(frame.astype(np.float32) * config.DARKEN_FACTOR, 0, 255).astype(np.uint8)

            # 4) Vignette overlay
            frame = np.clip(frame.astype(np.float32) * vignette, 0, 255).astype(np.uint8)

            # 5) Film grain — screen blend (visible on dark AND bright areas)
            noise = np.random.normal(0, 22.0, (H, W, 3)).astype(np.float32)
            f32   = frame.astype(np.float32)
            frame = np.clip(f32 + noise * (1.0 - f32 / 255.0), 0, 255).astype(np.uint8)

            # 6) Karaoke caption overlay
            global_t = t + time_offset
            cap_rgba  = _render_full_caption_overlay(W, H, karaoke_lines, quote_text, global_t)
            base_img  = Image.fromarray(frame).convert("RGBA")
            cap_img   = Image.fromarray(cap_rgba, "RGBA")
            base_img.alpha_composite(cap_img)
            return np.array(base_img.convert("RGB"))

        clip = mp.VideoClip(make_frame, duration=duration, is_mask=False)
        return clip.with_fps(config.VIDEO_FPS)


    # ── master assembly ────────────────────────────────
    def assemble(
        self,
        image_paths: list[str | Path],
        audio_path: str | Path,
        quote_text: str,
        output_path: str | Path,
    ) -> Path:
        """
        Build the final Shorts video.

        Parameters
        ----------
        image_paths : list of paths to scene images (3 expected).
        audio_path  : path to the voiceover WAV.
        quote_text  : the Stoic quote (shown at top + used as karaoke text).
        output_path : where to save the MP4.
        """
        mp = _moviepy()
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        W, H = config.VIDEO_WIDTH, config.VIDEO_HEIGHT

        # ── Load audio ──────────────────────────────────────────
        audio_clip     = mp.AudioFileClip(str(audio_path))
        total_duration = audio_clip.duration
        n_images       = len(image_paths)
        crossfade      = config.CROSSFADE_DURATION

        scene_dur = (total_duration + crossfade * (n_images - 1)) / n_images
        step      = scene_dur - crossfade   # seconds between scene start times
        logger.info(
            "Total audio: %.1fs · %d images · %.1fs per scene (%.1fs crossfade)",
            total_duration, n_images, scene_dur, crossfade,
        )

        # ── Word timestamps for karaoke captions ────────────────
        words         = _get_word_timestamps(Path(audio_path))
        karaoke_lines = _build_karaoke_lines(words)
        logger.info("Karaoke: %d lines from %d words.", len(karaoke_lines), len(words))

        # ── Prepare image arrays ─────────────────────────────────
        arrays = [_center_crop_resize(Path(p), W, H) for p in image_paths]

        # ── Build scene clips with randomised Ken Burns motion ───
        effect_presets = [
            {"zoom_start": 1.0,  "zoom_end": 1.12, "pan_x":  0.6, "pan_y":  0.3},
            {"zoom_start": 1.05, "zoom_end": 1.0,  "pan_x": -0.4, "pan_y": -0.5},
            {"zoom_start": 1.0,  "zoom_end": 1.08, "pan_x":  0.0, "pan_y":  0.7},
            {"zoom_start": 1.08, "zoom_end": 1.0,  "pan_x":  0.5, "pan_y":  0.0},
            {"zoom_start": 1.0,  "zoom_end": 1.15, "pan_x": -0.6, "pan_y":  0.4},
        ]
        random.shuffle(effect_presets)

        scene_clips = []
        for i, arr in enumerate(arrays):
            preset = effect_presets[i % len(effect_presets)]
            clip = self._make_scene_clip(
                arr, scene_dur,
                karaoke_lines=karaoke_lines,
                quote_text=quote_text,
                time_offset=i * step,
                **preset,
            )
            scene_clips.append(clip)

        # ── Manual cross-fade assembly (reliable in moviepy 2.x) ─
        def make_final_frame(t: float) -> np.ndarray:
            idx   = min(int(t / step), n_images - 1)
            s_t   = t - idx * step
            in_cf = s_t > scene_dur - crossfade and idx + 1 < n_images
            if in_cf:
                blend  = max(0.0, min(1.0, (s_t - (scene_dur - crossfade)) / crossfade))
                next_t = max(0.0, s_t - (scene_dur - crossfade))
                fa     = scene_clips[idx].get_frame(min(s_t, scene_dur - 0.001))
                fb     = scene_clips[idx + 1].get_frame(min(next_t, scene_dur - 0.001))
                return ((1.0 - blend) * fa + blend * fb).astype(np.uint8)
            return scene_clips[idx].get_frame(min(s_t, scene_dur - 0.001))

        final_video = mp.VideoClip(make_final_frame, duration=total_duration, is_mask=False)
        final_video = final_video.with_fps(config.VIDEO_FPS)

        # ── Mix background music ─────────────────────────────────
        mixed_audio = self._mix_bg_music(audio_clip, total_duration)
        final_video = final_video.with_audio(mixed_audio)

        # ── Export ───────────────────────────────────────────────
        logger.info("Rendering MP4 → %s", output_path)
        final_video.write_videofile(
            str(output_path),
            fps=config.VIDEO_FPS,
            codec=config.VIDEO_CODEC,
            audio_codec="aac",
            bitrate="8M",
            preset="medium",
            threads=4,
            logger="bar",
        )

        audio_clip.close()
        final_video.close()
        for c in scene_clips:
            c.close()

        logger.info("Video rendered successfully: %s", output_path)
        return output_path

    # ── background music mixer ────────────────────────
    def _mix_bg_music(self, voice_clip, total_duration: float):
        """Mix voiceover with ambient music at low volume.
        Auto-generates a procedural drone if assets/music/ is empty.
        """
        mp         = _moviepy()
        music_dir  = config.BASE_DIR / "assets" / "music"
        music_dir.mkdir(parents=True, exist_ok=True)
        music_files = (
            list(music_dir.glob("*.mp3")) +
            [p for p in music_dir.glob("*.wav") if not p.name.startswith("_")]
        )

        if not music_files:
            gen_path = music_dir / "_auto_ambient.wav"
            if not gen_path.exists():
                _generate_ambient_music(gen_path, duration=max(total_duration + 15, 120.0))
            music_files = [gen_path]

        track_path = random.choice(music_files)
        logger.info("Background music: %s", track_path.name)

        try:
            music = mp.AudioFileClip(str(track_path))
            if music.duration < total_duration:
                loops = int(total_duration / music.duration) + 1
                music = mp.concatenate_audioclips([music] * loops)
            music = music.subclipped(0, total_duration)
            music = music.with_volume_scaled(config.BG_MUSIC_VOLUME)
            return mp.CompositeAudioClip([voice_clip, music])
        except Exception as exc:
            logger.warning("Background music failed (%s) — voice only.", exc)
            return voice_clip

    # ── DB-aware method ────────────────────────────────
    def process(self, video: Video) -> Video:
        """Assemble the final MP4 for a Video row, advance status to RENDER."""
        image_paths = json.loads(video.image_paths)
        audio_path = video.audio_path
        quote_text = video.quote

        out_file = config.OUTPUT_DIR / f"video_{video.id}" / f"short_{video.id}.mp4"
        self.assemble(image_paths, audio_path, quote_text, out_file)

        session = get_session()
        try:
            v = session.get(Video, video.id)
            v.video_path = str(out_file)
            v.status = Status.RENDER
            session.commit()
            session.refresh(v)
            logger.info("Video %d → status RENDER ✓", v.id)
            return v
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
