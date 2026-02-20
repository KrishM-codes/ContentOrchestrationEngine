"""
upload.py — Batch-upload all rendered videos to YouTube (private).

Finds every video at RENDER status and uploads them one by one.
Tokens are cached in yt_token.json — no browser consent after the first run.

Usage
-----
    python upload.py              # upload all rendered videos
    python upload.py --id 12      # upload only project #12
    python upload.py --dry-run    # list what would be uploaded without uploading
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime

from rich.console import Console
from rich.logging import RichHandler
from rich.table import Table

import config
from database import init_db, get_session, Video, Status

console = Console()


def _setup_logging():
    log_file = config.LOGS_DIR / f"upload_{datetime.now():%Y%m%d_%H%M%S}.log"
    logging.basicConfig(
        level=getattr(logging, config.LOG_LEVEL, logging.INFO),
        format="%(message)s",
        datefmt="[%X]",
        handlers=[
            RichHandler(console=console, rich_tracebacks=True, markup=True),
            logging.FileHandler(str(log_file), encoding="utf-8"),
        ],
    )
    return logging.getLogger("upload")


def _get_render_ready(video_id: int | None = None) -> list[Video]:
    """Return all videos at RENDER status (or a specific one by ID)."""
    session = get_session()
    q = session.query(Video).filter(Video.status == Status.RENDER)
    if video_id is not None:
        q = q.filter(Video.id == video_id)
    videos = q.order_by(Video.id.asc()).all()
    session.close()
    return videos


def _show_table(videos: list[Video], title: str = "Videos to upload"):
    table = Table(title=title, show_lines=True)
    table.add_column("ID", style="bold")
    table.add_column("Title", max_width=50)
    table.add_column("Video Path", max_width=60)
    for v in videos:
        table.add_row(str(v.id), v.title or "—", v.video_path or "—")
    console.print(table)


def main():
    parser = argparse.ArgumentParser(
        description="Batch-upload rendered videos to YouTube (private).",
    )
    parser.add_argument(
        "--id", type=int, default=None,
        help="Upload only this project ID.",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="List videos that would be uploaded, without uploading.",
    )
    args = parser.parse_args()

    logger = _setup_logging()
    init_db()

    videos = _get_render_ready(args.id)

    if not videos:
        if args.id:
            console.print(f"[yellow]Project #{args.id} is not at RENDER status.[/yellow]")
        else:
            console.print("[yellow]No videos at RENDER status — nothing to upload.[/yellow]")
        return

    _show_table(videos)

    if args.dry_run:
        console.print(f"\n[cyan]Dry run — {len(videos)} video(s) would be uploaded.[/cyan]")
        return

    console.print(f"\n[cyan]Uploading {len(videos)} video(s) to YouTube (private)…[/cyan]\n")

    from engines.uploader import UploaderEngine
    uploader = UploaderEngine()

    success = 0
    failed  = 0

    for i, video in enumerate(videos, 1):
        console.rule(
            f"[bold cyan]Uploading {i}/{len(videos)} — "
            f"#{video.id} : {video.title or 'Untitled'}"
        )
        try:
            video = uploader.process(video)
            console.print(
                f"  [green]✓[/green] Uploaded → "
                f"https://youtu.be/{video.youtube_id}"
            )
            success += 1
        except Exception as exc:
            logger.error("Upload failed for #%d: %s", video.id, exc, exc_info=True)
            console.print(f"  [red]✗[/red] Failed: {exc}")
            failed += 1

    # Summary
    console.rule("[bold green]Upload batch complete")
    console.print(f"  Uploaded : [green]{success}[/green]")
    if failed:
        console.print(f"  Failed   : [red]{failed}[/red]")
    console.print()


if __name__ == "__main__":
    main()
