"""
database.py — SQLAlchemy models & helpers for the YTAutomation pipeline.

Table: videos
Tracks each project through the pipeline stages:
    topic → script → audio → visuals → render → done
"""

from datetime import datetime, timezone
from sqlalchemy import (
    create_engine, Column, Integer, String, Text, DateTime, Enum as SAEnum,
)
from sqlalchemy.orm import declarative_base, sessionmaker
import enum
import config

# ─────────────────────────────────────────────
# Pipeline status enum
# ─────────────────────────────────────────────

class Status(str, enum.Enum):
    TOPIC    = "topic"      # topic generated, awaiting script
    SCRIPT   = "script"     # script ready, awaiting audio
    AUDIO    = "audio"      # audio done, awaiting visuals
    VISUALS  = "visuals"    # images downloaded, awaiting render
    RENDER   = "render"     # video assembled, awaiting upload
    UPLOAD   = "upload"     # uploaded to YouTube — pipeline complete
    FAILED   = "failed"     # something broke — inspect logs


# ─────────────────────────────────────────────
# ORM base & engine
# ─────────────────────────────────────────────
Base = declarative_base()
engine = create_engine(config.DATABASE_URL, echo=False)
Session = sessionmaker(bind=engine)


class Video(Base):
    """One row = one Shorts project being moved through the pipeline."""

    __tablename__ = "videos"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    topic         = Column(String(512), nullable=True)
    title         = Column(String(512), nullable=True)

    # Full JSON blob from the Brain engine
    script_json   = Column(Text, nullable=True)

    # Extracted fields (for quick access without parsing JSON every time)
    quote         = Column(Text, nullable=True)
    elaboration   = Column(Text, nullable=True)
    image_prompts = Column(Text, nullable=True)   # JSON list stored as text

    # File paths
    audio_path    = Column(String(1024), nullable=True)
    image_paths   = Column(Text, nullable=True)    # JSON list of local file paths
    video_path    = Column(String(1024), nullable=True)
    youtube_id    = Column(String(64), nullable=True)    # YouTube video ID after upload

    # Pipeline state
    status        = Column(SAEnum(Status), default=Status.TOPIC, nullable=False)
    error_msg     = Column(Text, nullable=True)

    # Timestamps
    created_at    = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at    = Column(DateTime,
                           default=lambda: datetime.now(timezone.utc),
                           onupdate=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return (
            f"<Video id={self.id} topic={self.topic!r:.40} "
            f"status={self.status.value}>"
        )


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def init_db():
    """Create tables if they don't exist yet."""
    Base.metadata.create_all(engine)


def get_session():
    """Return a new DB session (caller must close/commit)."""
    return Session()


def get_last_n_titles(n: int = 5) -> list[str]:
    """Return up to *n* most recent video titles for context."""
    with Session() as s:
        rows = (
            s.query(Video.title)
            .filter(Video.title.isnot(None))
            .order_by(Video.id.desc())
            .limit(n)
            .all()
        )
    return [r.title for r in rows]


def get_next_pending() -> "Video | None":
    """Return the oldest project that hasn't reached RENDER status."""
    with Session() as s:
        return (
            s.query(Video)
            .filter(Video.status.notin_([Status.UPLOAD, Status.RENDER, Status.FAILED]))
            .order_by(Video.id.asc())
            .first()
        )
