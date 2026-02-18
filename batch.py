#!/usr/bin/env python
"""
batch.py — Generate multiple Stoic Shorts in sequence

Usage:
    python batch.py 5           # Generate 5 videos
    python batch.py 5 --status  # Show status of batch
"""

import argparse
import logging
import sys
from datetime import datetime
from rich.console import Console

import database as db
from main import _step_topic_and_script, _run_pipeline

console = Console()


def setup_logging(batch_id: str):
    """Setup logging for batch run."""
    log_file = db.config.LOGS_DIR / f"batch_{batch_id}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="[%(asctime)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(str(log_file)),
            logging.StreamHandler(),
        ],
    )
    return logging.getLogger("batch")


def generate_batch(count: int):
    """Generate *count* videos sequentially."""
    batch_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    logger = setup_logging(batch_id)

    db.init_db()
    console.rule(f"[bold cyan]Batch Run: {count} Videos[/]")
    console.print(f"Batch ID: [bold]{batch_id}[/]")

    for i in range(1, count + 1):
        console.rule(f"[bold yellow]Video {i}/{count}[/]")
        try:
            # Create new project
            video = _step_topic_and_script(logger)
            console.print(
                f"  [green]✓[/green] Project [bold]#{video.id}[/bold] created\n"
                f"    Topic: {video.topic}\n"
                f"    Title: {video.title}"
            )

            # Run full pipeline
            _run_pipeline(video, logger)

        except Exception as e:
            console.print(f"[red]✗ Video {i}/{count} failed: {e}[/red]")
            logger.exception("Video %d failed", i)
            continue

    console.rule("[bold green]Batch Complete")
    show_batch_status(batch_id)


def show_batch_status(batch_id: str = None):
    """Show all videos or just those from a specific batch."""
    session = db.get_session()
    try:
        query = session.query(db.Video).order_by(db.Video.id.desc())
        if batch_id:
            # Filter by session (would need timestamp in DB for true batching)
            pass
        rows = query.limit(20).all()
        session.close()

        if not rows:
            console.print("[yellow]No projects found.[/]")
            return

        from rich.table import Table

        table = Table(title="Recent Projects", show_lines=True)
        table.add_column("ID", style="bold")
        table.add_column("Title", max_width=40)
        table.add_column("Status")
        table.add_column("Video Path", max_width=50)

        status_colors = {
            db.Status.TOPIC: "blue",
            db.Status.SCRIPT: "cyan",
            db.Status.AUDIO: "magenta",
            db.Status.VISUALS: "yellow",
            db.Status.RENDER: "green",
            db.Status.FAILED: "red",
        }

        for v in rows:
            color = status_colors.get(v.status, "white")
            table.add_row(
                str(v.id),
                v.title or "—",
                f"[{color}]{v.status.value}[/{color}]",
                v.video_path or "—",
            )

        console.print(table)
    finally:
        session.close()


def main():
    parser = argparse.ArgumentParser(
        description="Generate multiple Stoic Shorts in batch",
    )
    parser.add_argument("count", type=int, nargs="?", default=1,
                        help="Number of videos to generate (default: 1)")
    parser.add_argument("--status", action="store_true",
                        help="Show batch status and exit")
    args = parser.parse_args()

    if args.status:
        show_batch_status()
        return 0

    if args.count < 1:
        console.print("[red]Count must be >= 1[/]")
        return 1

    generate_batch(args.count)
    return 0


if __name__ == "__main__":
    sys.exit(main())
