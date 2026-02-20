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


def _create_organic_grain_overlay(w: int, h: int, seed: int = 0) -> np.ndarray:
    """
    Generate organic, unevenly-distributed film grain (like the reference image).

    Three layers composited with a low-frequency spatial variation map:
      1. Fine base dust      — exponential heavy-tail, 0.8% frame coverage
      2. Medium speckles     — scattered points softly spread 1-2 px
      3. Rare large blobs    — irregular bright particles
      4. Spatial variation   — low-freq map so grain is heavier in patches

    Returns float32 (h, w, 3) in range 0-1 for screen-blend compositing.
    """
    rng = np.random.RandomState(seed)

    # Layer 1: fine base dust
    fine = rng.exponential(0.015, (h, w)).astype(np.float32)
    fine_mask = (rng.random((h, w)) < 0.008).astype(np.float32)
    fine = np.clip(fine * fine_mask, 0.0, 0.45)

    # Layer 2: medium speckles (sparser, brighter)
    med = np.zeros((h, w), dtype=np.float32)
    n_med = int(w * h * 0.0012)
    xs_m = rng.randint(0, w, n_med)
    ys_m = rng.randint(0, h, n_med)
    med[ys_m, xs_m] = rng.uniform(0.35, 1.0, n_med).astype(np.float32)
    try:
        from scipy.ndimage import uniform_filter
        med = uniform_filter(med, size=2)
    except Exception:
        pass
    med = np.clip(med * 2.2, 0.0, 1.0)

    # Layer 3: rare large irregular blobs
    large = np.zeros((h, w), dtype=np.float32)
    n_large = max(1, int(w * h * 0.00006))
    for _ in range(n_large):
        x = rng.randint(3, w - 3)
        y = rng.randint(3, h - 3)
        r = rng.randint(2, 7)
        b = rng.uniform(0.5, 1.0)
        y1, y2 = max(0, y - r), min(h, y + r)
        x1, x2 = max(0, x - r), min(w, x + r)
        ph, pw = y2 - y1, x2 - x1
        if ph > 0 and pw > 0:
            large[y1:y2, x1:x2] = np.clip(
                large[y1:y2, x1:x2] + b * rng.uniform(0.3, 1.0, (ph, pw)).astype(np.float32), 0, 1
            )

    # Layer 4: spatial variation map (low-freq — makes grain clumped/uneven)
    var_map = rng.uniform(0.3, 1.0, (7, 5)).astype(np.float32)
    var_img = Image.fromarray((var_map * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)
    variation = np.array(var_img).astype(np.float32) / 255.0

    combined = np.clip((fine * 1.3 + med * 0.9 + large * 0.55) * variation, 0.0, 1.0)
    return np.stack([combined, combined, combined], axis=-1)


_GRAIN_TILES: list[np.ndarray] = []
_GRAIN_TILE_W: int = 0
_GRAIN_TILE_H: int = 0


def _get_grain_tiles(w: int, h: int) -> list[np.ndarray]:
    """Return (or generate) 16 pre-computed grain tiles for efficient animation cycling."""
    global _GRAIN_TILES, _GRAIN_TILE_W, _GRAIN_TILE_H
    if _GRAIN_TILES and _GRAIN_TILE_W == w and _GRAIN_TILE_H == h:
        return _GRAIN_TILES
    logger.info("Pre-computing grain tiles (%dx%d) …", w, h)
    _GRAIN_TILES    = [_create_organic_grain_overlay(w, h, seed=i) for i in range(16)]
    _GRAIN_TILE_W   = w
    _GRAIN_TILE_H   = h
    return _GRAIN_TILES


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Scene-specific visual effect classes
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class _FlakeEffect:
    """Animated white snow / dust flakes slowly drifting downward."""

    def __init__(self, w: int, h: int, n_flakes: int = 90, seed: int = 0):
        rng        = np.random.RandomState(seed)
        self.w, self.h = w, h
        self.n     = n_flakes
        self.x0    = rng.uniform(0, w, n_flakes).astype(np.float32)
        self.y0    = rng.uniform(0, h, n_flakes).astype(np.float32)
        self.r     = rng.randint(1, 6, n_flakes)
        self.vx    = rng.uniform(-4.0,  4.0, n_flakes).astype(np.float32)
        self.vy    = rng.uniform(10.0, 32.0, n_flakes).astype(np.float32)
        self.alpha = rng.uniform(0.28, 0.85, n_flakes).astype(np.float32)

    def render(self, t: float) -> np.ndarray:
        """Return float32 (h, w, 3) overlay for screen blending."""
        img  = Image.new("L", (self.w, self.h), 0)
        draw = ImageDraw.Draw(img)
        for i in range(self.n):
            x = int((self.x0[i] + self.vx[i] * t) % self.w)
            y = int((self.y0[i] + self.vy[i] * t) % self.h)
            r = int(self.r[i])
            a = int(self.alpha[i] * 255)
            draw.ellipse([x - r, y - r, x + r, y + r], fill=a)
        arr = np.array(img).astype(np.float32) / 255.0
        return np.stack([arr, arr, arr], axis=-1)


class _RaysEffect:
    """Diagonal god-ray streaks that drift slowly across the frame."""

    def __init__(self, w: int, h: int, n_rays: int = 3, seed: int = 0):
        rng         = np.random.RandomState(seed + 100)
        self.w, self.h = w, h
        self.n      = n_rays
        self.cx     = rng.uniform(0.15, 0.85, n_rays).astype(np.float32)
        self.angle  = rng.uniform(20.0, 60.0, n_rays).astype(np.float32)
        self.width  = rng.uniform(0.05, 0.14, n_rays).astype(np.float32)
        self.bright = rng.uniform(0.08, 0.20, n_rays).astype(np.float32)
        self.spd    = rng.uniform(-0.015, 0.015, n_rays).astype(np.float32)
        Y, X        = np.mgrid[0:h, 0:w]
        self._Xn    = (X / w).astype(np.float32)
        self._Yn    = (Y / h).astype(np.float32)

    def render(self, t: float) -> np.ndarray:
        overlay = np.zeros((self.h, self.w), dtype=np.float32)
        for i in range(self.n):
            cx      = float(self.cx[i]) + float(self.spd[i]) * t
            ang     = float(self.angle[i]) * math.pi / 180.0
            dist    = (self._Xn - cx) * math.cos(ang) + self._Yn * (-math.sin(ang))
            w_sq    = 2.0 * float(self.width[i]) ** 2
            ray     = np.exp(-(dist ** 2) / w_sq) * float(self.bright[i])
            overlay = np.maximum(overlay, ray.astype(np.float32))
        return np.stack([overlay, overlay, overlay], axis=-1)


def _apply_glow_bloom(f32: np.ndarray, strength: float = 0.22) -> np.ndarray:
    """Soft bloom: blur only the bright areas and screen-blend them back."""
    lum     = (0.299 * f32[:, :, 0] + 0.587 * f32[:, :, 1]
               + 0.114 * f32[:, :, 2]).astype(np.float32)
    bright  = np.clip((lum - 0.52) * 2.4, 0.0, 1.0)
    bright3 = np.stack([bright, bright, bright], axis=-1)
    src     = (bright3 * f32 * 255.0).clip(0, 255).astype(np.uint8)
    blurred = np.array(
        Image.fromarray(src).filter(ImageFilter.GaussianBlur(radius=12))
    ).astype(np.float32) / 255.0 * strength
    return np.clip(1.0 - (1.0 - f32) * (1.0 - blurred), 0.0, 1.0)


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

WORDS_PER_KARAOKE_LINE = 6  # rendered as 2 rows of 3
WORDS_PER_ROW          = 3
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

    TOP    — Stoic quote, ivory text.
    BOTTOM — 2 rows × 3 words; active word amber/gold, rest white. No appear/hide.

    Returns RGBA uint8 array (h, w, 4).
    """
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw   = ImageDraw.Draw(canvas)

    # ── TOP: Fixed quote ───────────────────────────────────────────
    q_font = _get_system_font(48, bold=False)
    q_wrap = textwrap.wrap(f'"{quote_text}"', width=34)
    for i, line in enumerate(q_wrap[:3]):
        bbox = q_font.getbbox(line)
        tw   = bbox[2] - bbox[0]
        tx   = (w - tw) // 2
        ty   = 140 + i * 62   # shifted a bit downward
        draw.text((tx + 2, ty + 2), line, font=q_font, fill=(0, 0, 0, 160))
        draw.text((tx, ty),         line, font=q_font, fill=(240, 228, 196, 220))

    # -- BOTTOM: 2-row karaoke block -----------------------------------------
    if not karaoke_lines:
        return np.array(canvas)

    # Show active line; fall back to next upcoming line
    active_line = None
    for line in karaoke_lines:
        if line["start"] - 0.15 <= t <= line["end"] + 0.5:
            active_line = line
            break
    if active_line is None:
        for line in karaoke_lines:
            if line["start"] > t:
                active_line = line
                break
    if active_line is None:
        return np.array(canvas)

    SPACE_PX = 18
    ROW_GAP  = 96
    k_font   = _get_system_font(74, bold=False)
    y_start  = int(h * 0.70)

    all_words = active_line["words"]
    rows = [all_words[i : i + WORDS_PER_ROW] for i in range(0, len(all_words), WORDS_PER_ROW)]

    for row_idx, row_words in enumerate(rows):
        y_pos = y_start + row_idx * ROW_GAP

        word_layout: list[dict] = []
        for wd in row_words:
            is_active = wd["start"] - 0.08 <= t <= wd["end"] + 0.08
            color = (255, 210, 40, 255) if is_active else (255, 255, 255, 230)
            bbox  = k_font.getbbox(wd["word"])
            word_layout.append({"word": wd["word"], "color": color, "font": k_font,
                                 "w": bbox[2] - bbox[0]})

        total_w = sum(itm["w"] for itm in word_layout) + SPACE_PX * max(0, len(word_layout) - 1)

        max_w = int(w * 0.88)
        if total_w > max_w and word_layout:
            scale = max_w / total_w
            nf    = _get_system_font(max(40, int(74 * scale)), bold=False)
            for itm in word_layout:
                itm["font"] = nf
                itm["w"]    = nf.getbbox(itm["word"])[2] - nf.getbbox(itm["word"])[0]
            total_w = sum(itm["w"] for itm in word_layout) + SPACE_PX * max(0, len(word_layout) - 1)

        x = (w - total_w) // 2
        for itm in word_layout:
            color, font, word = itm["color"], itm["font"], itm["word"]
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
        effect_type: str = "grain",   # one of: grain | flakes | rays | glow
        effect_seed: int = 0,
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

        # Initialise scene-specific effect (outside closure for efficiency)
        if effect_type == "grain":
            grain_tiles = _get_grain_tiles(W, H)
            N_TILES     = len(grain_tiles)
            GRAIN_STR   = 0.32
            _fx         = None
        elif effect_type == "flakes":
            _fx         = _FlakeEffect(W, H, seed=effect_seed)
            grain_tiles = None
        elif effect_type == "rays":
            _fx         = _RaysEffect(W, H, seed=effect_seed)
            grain_tiles = None
        else:  # glow
            _fx         = None
            grain_tiles = None

        def make_frame(t: float) -> np.ndarray:
            frame = img_array.copy()

            # 1) Ken Burns zoom + drift pan
            frame = _apply_ken_burns(frame, t, duration, zoom_start, zoom_end, pan_x, pan_y)

            # 2-5) All compositing in float32 — single uint8 cast at end preserves quality
            f32 = frame.astype(np.float32) / 255.0

            # 2) Breathe pulsation
            f32 = np.clip(f32 * (1.0 + 0.025 * math.sin(2 * math.pi * 0.2 * t)), 0.0, 1.0)

            # 3) Darken colour grade
            f32 = f32 * config.DARKEN_FACTOR

            # 4) Vignette
            f32 = np.clip(f32 * vignette, 0.0, 1.0)

            # 5) Scene-specific visual effect (each scene gets its own effect type)
            if effect_type == "grain":
                grain = grain_tiles[int(t * config.VIDEO_FPS) % N_TILES]
                f32   = np.clip(1.0 - (1.0 - f32) * (1.0 - grain * GRAIN_STR), 0.0, 1.0)
            elif effect_type == "flakes":
                flakes = _fx.render(t)
                f32    = np.clip(1.0 - (1.0 - f32) * (1.0 - flakes * 0.75), 0.0, 1.0)
            elif effect_type == "rays":
                rays = _fx.render(t)
                f32  = np.clip(1.0 - (1.0 - f32) * (1.0 - rays), 0.0, 1.0)
            else:  # glow
                f32 = _apply_glow_bloom(f32, strength=0.22)

            # Single float→uint8 conversion (proper rounding)
            frame = (f32 * 255.0 + 0.5).astype(np.uint8)

            # 6) Bake karaoke captions via PIL alpha_composite (after grain = text stays clean)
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
        topic: str = "",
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
            {"zoom_start": 1.03, "zoom_end": 1.10, "pan_x":  0.3, "pan_y": -0.6},
            {"zoom_start": 1.10, "zoom_end": 1.0,  "pan_x": -0.3, "pan_y":  0.5},
        ]
        random.shuffle(effect_presets)

        # Pool of visual effects — cycle so consecutive scenes differ
        _ALL_EFFECTS = ["flakes", "rays", "glow", "grain"]
        scene_effects = []
        for i in range(n_images):
            # Pick from pool but never repeat the previous effect
            pool = [e for e in _ALL_EFFECTS if not scene_effects or e != scene_effects[-1]]
            scene_effects.append(random.choice(pool))
        rng_seed_base = random.randint(0, 9999)

        scene_clips = []
        for i, arr in enumerate(arrays):
            preset  = effect_presets[i % len(effect_presets)]
            etype   = scene_effects[i]
            logger.info("Scene %d/%d — effect: %s", i + 1, n_images, etype)
            clip = self._make_scene_clip(
                arr, scene_dur,
                karaoke_lines=karaoke_lines,
                quote_text=quote_text,
                time_offset=i * step,
                effect_type=etype,
                effect_seed=rng_seed_base + i,
                **preset,
            )
            scene_clips.append(clip)

        # ── Manual cross-fade assembly (reliable in moviepy 2.x) ─
        fade_sec = getattr(config, "FADE_TO_BLACK", 1.2)

        def make_final_frame(t: float) -> np.ndarray:
            idx   = min(int(t / step), n_images - 1)
            s_t   = t - idx * step
            in_cf = s_t > scene_dur - crossfade and idx + 1 < n_images
            if in_cf:
                blend  = max(0.0, min(1.0, (s_t - (scene_dur - crossfade)) / crossfade))
                next_t = max(0.0, s_t - (scene_dur - crossfade))
                fa     = scene_clips[idx].get_frame(min(s_t, scene_dur - 0.001))
                fb     = scene_clips[idx + 1].get_frame(min(next_t, scene_dur - 0.001))
                frame  = ((1.0 - blend) * fa + blend * fb).astype(np.uint8)
            else:
                frame = scene_clips[idx].get_frame(min(s_t, scene_dur - 0.001))

            # Apply fade-to-black at the very end
            remaining = total_duration - t
            if remaining < fade_sec:
                alpha = max(0.0, remaining / fade_sec)
                frame = (frame.astype(np.float32) * alpha).astype(np.uint8)
            return frame

        final_video = mp.VideoClip(make_final_frame, duration=total_duration, is_mask=False)
        final_video = final_video.with_fps(config.VIDEO_FPS)

        # ── Mix background music ─────────────────────────────────
        mixed_audio = self._mix_bg_music(audio_clip, total_duration, topic=topic)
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
    def _mix_bg_music(self, voice_clip, total_duration: float, topic: str = ""):
        """
        Mix voiceover with:
          1. Main BGM  — _pinned_bgm.* (user’s chosen Stoic track from YT)
                          falls back to yt-dlp / generated drone if absent.
          2. Thunder   — _thunder.* at very low volume (random start each video).
        """
        mp        = _moviepy()
        music_dir = config.BASE_DIR / "assets" / "music"
        music_dir.mkdir(parents=True, exist_ok=True)

        # ── 1. Choose main BGM track ──────────────────────────────────
        pinned = (
            list(music_dir.glob("_pinned_bgm.m4a")) +
            list(music_dir.glob("_pinned_bgm.webm")) +
            list(music_dir.glob("_pinned_bgm.mp3")) +
            list(music_dir.glob("_pinned_bgm.wav"))
        )
        if pinned:
            main_path = pinned[0]
            logger.info("Using pinned BGM: %s", main_path.name)
        else:
            from engines.music import ensure_track
            main_path = ensure_track(topic)
            if main_path is None:
                gen_path = music_dir / "_auto_ambient.wav"
                if not gen_path.exists():
                    _generate_ambient_music(gen_path, duration=max(total_duration + 15, 120.0))
                main_path = gen_path

        audio_layers = [voice_clip]
        try:
            music = mp.AudioFileClip(str(main_path))
            BGM_START = 12.0  # skip intro — clip from 12s where it gets interesting
            if music.duration > BGM_START + total_duration:
                music = music.subclipped(BGM_START, BGM_START + total_duration)
            else:
                # Track shorter than needed after offset — loop then slice
                if music.duration < total_duration:
                    loops = int(total_duration / music.duration) + 2
                    music = mp.concatenate_audioclips([music] * loops)
                music = music.subclipped(min(BGM_START, music.duration * 0.1), None)
                music = music.subclipped(0, total_duration)
            music = music.with_volume_scaled(config.BG_MUSIC_VOLUME)
            audio_layers.append(music)
            logger.info("BGM layer ready (%s, start=%.0fs, vol=%.0f%%)",
                        main_path.name, BGM_START, config.BG_MUSIC_VOLUME * 100)
        except Exception as exc:
            logger.warning("Main BGM failed (%s) — voice only.", exc)
            return voice_clip

        # ── 2. Thunder overlay (random start for variety) ───────────────
        thunder_files = (
            list(music_dir.glob("_thunder.m4a")) +
            list(music_dir.glob("_thunder.webm")) +
            list(music_dir.glob("_thunder.mp3")) +
            list(music_dir.glob("_thunder.wav"))
        )
        if thunder_files:
            try:
                thunder   = mp.AudioFileClip(str(thunder_files[0]))
                max_start = max(0.0, thunder.duration - total_duration)
                t_start   = random.uniform(0.0, max_start) if max_start > 2 else 0.0
                if thunder.duration - t_start < total_duration:
                    loops   = int(total_duration / thunder.duration) + 2
                    thunder = mp.concatenate_audioclips([thunder] * loops)
                thunder = thunder.subclipped(t_start, t_start + total_duration)
                thunder = thunder.with_volume_scaled(0.022)   # very subtle rumble
                audio_layers.append(thunder)
                logger.info("Thunder layer: start=%.1fs", t_start)
            except Exception as exc:
                logger.warning("Thunder overlay failed (%s) — skipped.", exc)

        return mp.CompositeAudioClip(audio_layers)

    # ── DB-aware method ────────────────────────────────
    def process(self, video: Video) -> Video:
        """Assemble the final MP4 for a Video row, advance status to RENDER."""
        image_paths = json.loads(video.image_paths)
        audio_path = video.audio_path
        quote_text = video.quote
        topic      = video.topic or ""

        out_file = config.OUTPUT_DIR / f"video_{video.id}" / f"short_{video.id}.mp4"
        self.assemble(image_paths, audio_path, quote_text, out_file, topic=topic)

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
