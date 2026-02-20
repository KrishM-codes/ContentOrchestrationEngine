"""
engines/uploader.py — YouTube Upload Engine.

Uploads the rendered MP4 to YouTube via the Data API v3 (OAuth 2.0)
in **private** mode.  Metadata (title, description, tags) comes from
the Brain engine's script_json.

First-run setup
---------------
1. Create a Google Cloud project at https://console.cloud.google.com
2. Enable "YouTube Data API v3"
3. Create OAuth 2.0 credentials → Desktop application
4. Download the JSON → save as  client_secret.json  in project root
5. On first upload the browser will open for consent — tokens are cached
   in yt_token.json for subsequent runs.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import config
from database import Video, Status, get_session

logger = logging.getLogger(__name__)

# Scopes required for uploading videos
_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def _get_authenticated_service():
    """
    Build an authenticated YouTube API service object.

    Uses cached tokens from YT_TOKEN_FILE when available;
    otherwise triggers the browser-based OAuth consent flow
    and saves the tokens for next time.
    """
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    creds = None
    token_path = Path(config.YT_TOKEN_FILE)
    secret_path = Path(config.YT_CLIENT_SECRET)

    if not secret_path.exists():
        raise FileNotFoundError(
            f"YouTube OAuth client secret not found at:\n  {secret_path}\n\n"
            "Download it from Google Cloud Console → APIs & Services → Credentials\n"
            "and save as 'client_secret.json' in the project root."
        )

    # Load cached token
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), _SCOPES)

    # Refresh or re-authorise
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            logger.info("Refreshing expired YouTube token…")
            creds.refresh(Request())
        else:
            logger.info("Starting YouTube OAuth consent flow (browser will open)…")
            flow = InstalledAppFlow.from_client_secrets_file(
                str(secret_path), _SCOPES
            )
            creds = flow.run_local_server(port=0)

        # Persist for next run
        token_path.write_text(creds.to_json())
        logger.info("YouTube token saved → %s", token_path)

    return build("youtube", "v3", credentials=creds)


def _upload_video(
    file_path: str | Path,
    title: str,
    description: str,
    tags: list[str],
    category_id: str = "22",
    privacy: str = "private",
) -> str:
    """
    Upload a video file to YouTube and return the video ID.

    Parameters
    ----------
    file_path   : absolute path to the MP4.
    title       : video title.
    description : video description.
    tags        : list of tag strings.
    category_id : YouTube category (default 22 = People & Blogs).
    privacy     : "private", "unlisted", or "public".

    Returns
    -------
    str : the YouTube video ID (e.g. "dQw4w9WgXcQ").
    """
    from googleapiclient.http import MediaFileUpload

    youtube = _get_authenticated_service()

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": category_id,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(
        str(file_path),
        mimetype="video/mp4",
        resumable=True,
        chunksize=10 * 1024 * 1024,   # 10 MB chunks
    )

    logger.info("Starting YouTube upload: %s", title)
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            pct = int(status.progress() * 100)
            logger.info("  Upload progress: %d%%", pct)

    video_id = response["id"]
    logger.info(
        "Upload complete! Video ID: %s  →  https://youtu.be/%s",
        video_id, video_id,
    )
    return video_id


class UploaderEngine:
    """Upload rendered video to YouTube in private mode."""

    def process(self, video: Video) -> Video:
        """Upload the MP4 for *video* and advance status to UPLOAD."""
        if not video.video_path:
            raise ValueError(f"Video {video.id} has no video_path set.")

        video_file = Path(video.video_path)
        if not video_file.exists():
            raise FileNotFoundError(f"MP4 not found: {video_file}")

        # Extract metadata from script_json
        script = {}
        if video.script_json:
            try:
                script = json.loads(video.script_json)
            except Exception:
                pass

        title       = script.get("title", video.title or f"Stoic Short #{video.id}")
        description = script.get("description", "")
        tags        = script.get("tags", [])

        # Ensure tags is a list of strings
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]

        # Upload
        yt_id = _upload_video(
            file_path=video_file,
            title=title,
            description=description,
            tags=tags,
            category_id=config.YT_CATEGORY_ID,
            privacy="private",
        )

        # Update DB
        session = get_session()
        try:
            v = session.get(Video, video.id)
            v.youtube_id = yt_id
            v.status = Status.UPLOAD
            session.commit()
            session.refresh(v)
            logger.info("Video %d → status UPLOAD ✓  (yt=%s)", v.id, yt_id)
            return v
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
