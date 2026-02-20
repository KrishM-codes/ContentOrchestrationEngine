"""
main.py — The Manager (Orchestrator).

CLI entry point that drives the full Text-to-Video pipeline:

    1. Checks the DB for any unfinished project.
    2. If none exist, triggers the Brain to create a new one.
    3. Advances the project through:  Topic → Script → Audio → Visuals → Render.
    4. Stops after the final MP4 is written to disk.

Usage
-----
    python main.py              # run the full pipeline (one video)
    python main.py --new        # force-create a new project even if pending ones exist
    python main.py --status     # show all projects and their statuses
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime

from rich.console import Console
from rich.logging import RichHandler
from rich.table import Table

import config
from database import init_db, get_session, get_next_pending, Video, Status

console = Console()


# ─────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────

def _setup_logging():
    log_file = config.LOGS_DIR / f"run_{datetime.now():%Y%m%d_%H%M%S}.log"
    logging.basicConfig(
        level=getattr(logging, config.LOG_LEVEL, logging.INFO),
        format="%(message)s",
        datefmt="[%X]",
        handlers=[
            RichHandler(console=console, rich_tracebacks=True, markup=True),
            logging.FileHandler(str(log_file), encoding="utf-8"),
        ],
    )
    return logging.getLogger("pipeline")


# ─────────────────────────────────────────────
# Pipeline steps
# ─────────────────────────────────────────────

def _step_topic_and_script(logger) -> Video:
    """Create a brand-new project (topic + script) via the Brain engine."""
    from engines.brain import BrainEngine

    brain = BrainEngine()
    try:
        console.rule("[bold cyan]Brain Engine — Generating topic & script")
        video = brain.create_new_project()
        console.print(f"  [green]✓[/green] Project [bold]#{video.id}[/bold] created")
        console.print(f"    Topic : {video.topic}")
        console.print(f"    Title : {video.title}")
        return video
    finally:
        brain.close()


def _step_script(video: Video, logger) -> Video:
    """Generate a script for an existing topic-only row."""
    from engines.brain import BrainEngine

    brain = BrainEngine()
    try:
        console.rule("[bold cyan]Brain Engine — Writing script")
        video = brain.write_script_for(video)
        console.print(f"  [green]✓[/green] Script ready for project #{video.id}")
        return video
    finally:
        brain.close()


def _step_audio(video: Video, logger) -> Video:
    """Generate the voiceover via the Voice engine."""
    from engines.voice import VoiceEngine

    voice = VoiceEngine()
    console.rule("[bold cyan]Voice Engine — Generating audio")
    video = voice.process(video)
    console.print(f"  [green]✓[/green] Audio saved → {video.audio_path}")
    return video


def _step_visuals(video: Video, logger) -> Video:
    """Generate images via the Eyes engine."""
    from engines.eyes import EyesEngine

    eyes = EyesEngine()
    try:
        console.rule("[bold cyan]Eyes Engine — Generating images")
        video = eyes.process(video)
        paths = json.loads(video.image_paths)
        console.print(f"  [green]✓[/green] {len(paths)} images downloaded")
        return video
    finally:
        eyes.close()


def _step_render(video: Video, logger) -> Video:
    """Assemble the final MP4 via the Hands engine."""
    from engines.hands import HandsEngine

    hands = HandsEngine()
    console.rule("[bold cyan]Hands Engine — Assembling video")
    video = hands.process(video)
    console.print(f"  [green]✓[/green] Video rendered → {video.video_path}")
    return video


def _step_upload(video: Video, logger) -> Video:
    """Upload the rendered MP4 to YouTube via the Uploader engine."""
    from engines.uploader import UploaderEngine

    uploader = UploaderEngine()
    console.rule("[bold cyan]Uploader Engine — YouTube upload (private)")
    video = uploader.process(video)
    console.print(
        f"  [green]✓[/green] Uploaded to YouTube (private) → "
        f"https://youtu.be/{video.youtube_id}"
    )
    return video


# ─────────────────────────────────────────────
# State machine dispatcher
# ─────────────────────────────────────────────

_STEP_MAP = {
    Status.TOPIC:   _step_script,
    Status.SCRIPT:  _step_audio,
    Status.AUDIO:   _step_visuals,
    Status.VISUALS: _step_render,
    Status.RENDER:  _step_upload,
}


def _run_pipeline(video: Video, logger):
    """
    Drive *video* through every remaining pipeline stage until RENDER.
    On failure, mark the row as FAILED and re-raise.
    """
    session = get_session()
    try:
        while video.status in _STEP_MAP:
            step_fn = _STEP_MAP[video.status]
            logger.info("Running step for status=%s …", video.status.value)
            try:
                video = step_fn(video, logger)
            except Exception as exc:
                logger.error("Step %s failed: %s", video.status.value, exc, exc_info=True)
                v = session.get(Video, video.id)
                v.status = Status.FAILED
                v.error_msg = str(exc)[:2000]
                session.commit()
                raise

        console.rule("[bold green]Pipeline complete")
        console.print(
            f"  Final MP4  : [bold]{video.video_path}[/bold]\n"
            f"  YouTube    : https://youtu.be/{video.youtube_id or 'N/A'}\n"
            f"  Project ID : {video.id}\n"
            f"  Title      : {video.title}"
        )
    finally:
        session.close()


# ─────────────────────────────────────────────
# CLI: --status
# ─────────────────────────────────────────────

def _show_status():
    session = get_session()
    rows = session.query(Video).order_by(Video.id.desc()).limit(20).all()
    session.close()

    if not rows:
        console.print("[yellow]No projects in the database.[/yellow]")
        return

    table = Table(title="Recent Projects", show_lines=True)
    table.add_column("ID", style="bold")
    table.add_column("Topic", max_width=40)
    table.add_column("Title", max_width=40)
    table.add_column("Status")
    table.add_column("YouTube", max_width=30)
    table.add_column("Video Path", max_width=50)

    status_colors = {
        Status.TOPIC:   "blue",
        Status.SCRIPT:  "cyan",
        Status.AUDIO:   "magenta",
        Status.VISUALS: "yellow",
        Status.RENDER:  "bright_yellow",
        Status.UPLOAD:  "green",
        Status.FAILED:  "red",
    }

    for v in rows:
        color = status_colors.get(v.status, "white")
        table.add_row(
            str(v.id),
            v.topic or "—",
            v.title or "—",
            f"[{color}]{v.status.value}[/{color}]",
            f"youtu.be/{v.youtube_id}" if v.youtube_id else "—",
            v.video_path or "—",
        )

    console.print(table)


# ─────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="YTAutomation — Stoic Shorts Text-to-Video Pipeline",
    )
    parser.add_argument(
        "--new", action="store_true",
        help="Force-create a new project (ignore pending ones).",
    )
    parser.add_argument(
        "--status", action="store_true",
        help="Show all projects and exit.",
    )
    args = parser.parse_args()

    logger = _setup_logging()
    init_db()

    if args.status:
        _show_status()
        return

    # ── Find or create a project ──
    video = None
    if not args.new:
        # First check for videos awaiting upload (RENDER status)
        session = get_session()
        render_video = (
            session.query(Video)
            .filter(Video.status == Status.RENDER)
            .order_by(Video.id.asc())
            .first()
        )
        session.close()

        if render_video:
            video = render_video
            console.print(
                f"[yellow]Resuming project #{video.id}[/yellow] "
                f"(status={video.status.value} — ready for upload)"
            )
        else:
            video = get_next_pending()
            if video:
                console.print(
                    f"[yellow]Resuming project #{video.id}[/yellow] "
                    f"(status={video.status.value})"
                )

    if video is None:
        console.print("[cyan]No pending project — creating a new one…[/cyan]")
        video = _step_topic_and_script(logger)

    # ── Run the pipeline ──
    _run_pipeline(video, logger)


if __name__ == "__main__":
    main()
