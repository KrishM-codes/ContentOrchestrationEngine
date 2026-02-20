"""
engines/voice.py — The Voice Engine (Audio Generator).

Uses kokoro-onnx for local TTS with a deep male voice, then applies a
"tape-slow" pitch/speed shift to achieve that cinematic Stoic narrator feel.
"""

from __future__ import annotations

import logging
import urllib.request
import numpy as np
import soundfile as sf
from pathlib import Path

import config
from database import Video, Status, get_session

logger = logging.getLogger(__name__)


def _download_model_files() -> None:
    """Download Kokoro ONNX model and voices files if not present."""
    config.KOKORO_MODELS_DIR.mkdir(parents=True, exist_ok=True)

    files = [
        (config.KOKORO_MODEL_PATH,  config.KOKORO_MODEL_URL,  "kokoro-v1.0.onnx (~310 MB)"),
        (config.KOKORO_VOICES_PATH, config.KOKORO_VOICES_URL, "voices-v1.0.bin  (~10 MB)"),
    ]

    for dest, url, label in files:
        if dest.exists():
            logger.debug("Already present: %s", dest.name)
            continue

        logger.info("Downloading %s …", label)
        tmp = dest.with_suffix(".tmp")
        try:
            def _progress(block_num, block_size, total_size):
                if total_size > 0:
                    pct = min(100, block_num * block_size * 100 // total_size)
                    print(f"\r  {label}: {pct}%", end="", flush=True)

            urllib.request.urlretrieve(url, tmp, reporthook=_progress)
            print()  # newline after progress bar
            tmp.rename(dest)
            logger.info("Saved to %s", dest)
        except Exception as exc:
            if tmp.exists():
                tmp.unlink()
            raise RuntimeError(
                f"Failed to download {label} from {url}\n"
                f"Error: {exc}\n\n"
                f"You can download it manually and place it at:\n  {dest}"
            ) from exc


class VoiceEngine:
    """Generate a slow, deep voiceover WAV from script text."""

    def __init__(self):
        self._kokoro = None

    # ── lazy-load Kokoro model ─────────────────────────
    def _get_kokoro(self):
        if self._kokoro is None:
            try:
                from kokoro_onnx import Kokoro
                # Ensure model files exist (downloads them on first run)
                _download_model_files()
                self._kokoro = Kokoro(
                    str(config.KOKORO_MODEL_PATH),
                    str(config.KOKORO_VOICES_PATH),
                )
                logger.info("Kokoro TTS model loaded.")
            except Exception as e:
                logger.error("Failed to load Kokoro: %s", e)
                raise
        return self._kokoro

    # ── cinematic audio processing ─────────────────────
    @staticmethod
    def _process_audio(
        samples: np.ndarray,
        orig_sr: int,
        speed: float = 0.92,
        pitch_semitones: float = -1.5,
    ) -> tuple[np.ndarray, int]:
        """
        Apply two independent operations using librosa's phase vocoder:

        1. Time-stretch  — slows narration without touching pitch or formants.
           librosa uses a phase vocoder (STFT-based), so speech stays natural.

        2. Pitch-shift   — drops pitch by *pitch_semitones* semitones while
           keeping timing unchanged. -1 to -2 semitones adds gravitas without
           sounding robotic.

        Parameters
        ----------
        speed           : <1 → slower. 0.92 = 8% slower is imperceptible but
                          gives a weightier feel.
        pitch_semitones : negative = lower pitch. -1.5 is subtle and natural.
        """
        import librosa

        y = samples.astype(np.float32)

        # Step 1: time-stretch (preserves formants / naturalness)
        if abs(speed - 1.0) > 0.01:
            y = librosa.effects.time_stretch(y, rate=speed)

        # Step 2: pitch-shift (preserves duration)
        if abs(pitch_semitones) > 0.1:
            y = librosa.effects.pitch_shift(
                y, sr=orig_sr, n_steps=pitch_semitones,
                bins_per_octave=24,   # finer resolution = more natural
            )

        # Normalise to avoid clipping
        peak = np.max(np.abs(y))
        if peak > 0:
            y = y / peak * 0.92

        return y, orig_sr

    # ── public API ─────────────────────────────────────
    def synthesize(self, text: str, out_path: str | Path) -> Path:
        """
        Convert *text* to a WAV file at *out_path* with cinematic
        audio processing applied.

        Returns the resolved Path of the generated file.
        """
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        kokoro = self._get_kokoro()

        logger.info("Generating raw TTS (%d chars)…", len(text))
        samples, sr = kokoro.create(
            text,
            voice=config.VOICE_MODEL,
            speed=config.VOICE_SPEED,       # we apply our own timing after
            lang="en-us",
        )

        # Apply cinematic audio processing
        # logger.info(
        #     "Processing audio (speed=%.2f, pitch=%.1f semitones)…",
        #     config.VOICE_SPEED,
        #     config.VOICE_PITCH_SEMITONES,
        # )
        # processed, sr = self._process_audio(
        #     samples, sr,
        #     speed=config.VOICE_SPEED,
        #     pitch_semitones=config.VOICE_PITCH_SEMITONES,
        # )

        sf.write(str(out_path), samples, int(sr * config.VOICE_SPEED))
        logger.info("Audio saved → %s  (%.1f s)", out_path, len(samples) / (sr * config.VOICE_SPEED))
        return out_path

    # ── synthesize with dramatic pauses: hook → quote → elaboration → cta ──
    def _synthesize_with_pause(
        self, hook: str, quote: str, elaboration: str, cta: str,
        out_path: str | Path,
    ) -> Path:
        """
        Synthesize narration in four parts with silence gaps between each:
          hook → HOOK_PAUSE → quote → QUOTE_PAUSE → elaboration → ELAB_PAUSE → cta
        Creates cinematic pacing with dramatic beats between sections.
        """
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        kokoro = self._get_kokoro()
        parts: list[np.ndarray] = []
        effective_sr: int | None = None

        def _tts(label: str, text: str) -> np.ndarray:
            nonlocal effective_sr
            logger.info("TTS → %s (%d chars)…", label, len(text))
            samples, sr = kokoro.create(
                text, voice=config.VOICE_MODEL, speed=config.VOICE_SPEED, lang="en-us"
            )
            if effective_sr is None:
                effective_sr = int(sr * config.VOICE_SPEED)
            return samples

        def _silence(seconds: float) -> np.ndarray:
            logger.info("  ↳ pause %.2fs", seconds)
            return np.zeros(int(effective_sr * seconds), dtype=np.float32)

        # --- Section 1: Hook ---
        if hook and hook.strip():
            parts.append(_tts("hook", hook))
            parts.append(_silence(config.HOOK_PAUSE_SEC))

        # --- Section 2: Quote ---
        parts.append(_tts("quote", quote))
        parts.append(_silence(config.QUOTE_PAUSE_SEC))

        # --- Section 3: Elaboration ---
        parts.append(_tts("elaboration", elaboration))

        # --- Section 4: CTA ---
        if cta and cta.strip():
            parts.append(_silence(config.ELAB_PAUSE_SEC))
            parts.append(_tts("cta", cta))

        # --- Concatenate & write ---
        combined = np.concatenate(parts)
        sf.write(str(out_path), combined, effective_sr)
        duration = len(combined) / effective_sr
        logger.info("Audio saved → %s  (%.1f s)", out_path, duration)
        return out_path

    # ── DB-aware method ────────────────────────────────
    def process(self, video: Video) -> Video:
        """Generate voiceover for a Video row and advance status to AUDIO."""
        import json as _json

        # Extract hook + cta from script_json (new projects have them; older ones don't)
        hook = ""
        cta = ""
        if video.script_json:
            try:
                script = _json.loads(video.script_json)
                hook = script.get("hook", "")
                cta = script.get("cta", "")
            except Exception:
                pass

        out_file = config.OUTPUT_DIR / f"video_{video.id}" / "voiceover.wav"
        self._synthesize_with_pause(hook, video.quote, video.elaboration, cta, out_file)

        session = get_session()
        try:
            v = session.get(Video, video.id)
            v.audio_path = str(out_file)
            v.status = Status.AUDIO
            session.commit()
            session.refresh(v)
            logger.info("Video %d → status AUDIO", v.id)
            return v
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
