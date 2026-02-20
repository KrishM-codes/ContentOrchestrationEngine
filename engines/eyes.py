"""
engines/eyes.py - The Eyes Engine (Visual Generator).

Uses Selenium to automate Gemini's image-generation chat:
  1. Send each image prompt.
  2. Poll the DOM for the generated high-res <img> tag.
  3. Download & validate (reject thumbnails < 50 KB).
"""

from __future__ import annotations

import json
import logging
import re
import time
import requests
from pathlib import Path

from selenium.webdriver.common.by import By

import config
from database import Video, Status, get_session
from engines.browser import create_driver, send_message
from prompts import IMAGE_PROMPT_TEMPLATE

logger = logging.getLogger(__name__)


class EyesEngine:
    """Selenium-based Gemini image scraper."""

    def __init__(self):
        self.driver = None

    # -- lifecycle -----------------------------------------------
    def _get_driver(self):
        if self.driver is not None:
            return self.driver
        self.driver = create_driver()
        return self.driver

    def close(self):
        if self.driver:
            try:
                self.driver.quit()
            except Exception:
                pass
            self.driver = None

    # -- sending a prompt ----------------------------------------
    def _send_image_prompt(self, prompt_text: str) -> None:
        """Type *prompt_text* into the chat and press Send."""
        driver = self._get_driver()
        send_message(driver, prompt_text)
        logger.info("Image prompt sent - waiting for generation...")

    # -- image URL snapshot helper ------------------------------
    _IMG_SELECTORS = [
        "img.image",
        "img[src*='lh3.googleusercontent.com/gg-dl']",
        "img[src*='lh3.googleusercontent.com']",
        "message-content img",
        ".response-container img",
        "model-response img",
        ".generated-image img",
        "img[src*='generated']",
    ]

    def _get_all_image_urls(self) -> set:
        """
        Snapshot every image src currently visible on the page.
        Called BEFORE sending a prompt so we can identify NEW images afterwards.
        """
        driver = self._get_driver()
        urls: set[str] = set()
        try:
            for sel in self._IMG_SELECTORS:
                for el in driver.find_elements(By.CSS_SELECTOR, sel):
                    src = el.get_attribute("src")
                    if src and src.startswith("http"):
                        urls.add(src)
        except Exception:
            pass
        return urls

    # -- polling for the generated image -------------------------
    def _poll_image_url(self, baseline_urls: set) -> str:
        """
        Wait for Gemini to produce an image whose URL was NOT present
        before the prompt was sent (baseline_urls).  This guarantees we
        always capture the image that corresponds to the current prompt
        rather than one from a previous generation.
        """
        driver = self._get_driver()
        time.sleep(12)  # let Gemini start rendering before first poll

        for attempt in range(72):  # up to ~3.5 min
            try:
                current_urls = self._get_all_image_urls()
                new_urls = current_urls - baseline_urls

                if new_urls:
                    # Prefer the last-inserted URL (most recent Gemini response)
                    for candidate in reversed(list(new_urls)):
                        upgraded = self._upgrade_url(candidate)
                        if self._validate_size(upgraded):
                            logger.info(
                                "Found new image (attempt %d, %d new URLs in DOM)",
                                attempt, len(new_urls),
                            )
                            return upgraded

            except Exception as exc:
                logger.debug("Polling attempt %d: %s", attempt, exc)

            time.sleep(config.POLL_INTERVAL)

        raise RuntimeError("Timed out waiting for a valid image from Gemini.")

    @staticmethod
    def _upgrade_url(url: str) -> str:
        """Rewrite Google-hosted image URLs to fetch the highest resolution."""
        if "lh3.googleusercontent.com" in url:
            # Strip trailing quality suffix like -rj, -no, -k and upgrade resolution
            url = re.sub(r"=s\d+(-[a-z]+)?", "=s1920", url)
            url = re.sub(r"=w\d+-h\d+(-[a-z]+)?", "=w1080-h1920", url)
            if "=" not in url.split("/")[-1]:
                url += "=s1920"
        return url

    @staticmethod
    def _validate_size(url: str) -> bool:
        """Check that the image URL looks like a real image (not a thumbnail).

        Google-hosted images require browser session cookies — skip the HEAD
        request for those and rely on the download-time size check instead.
        """
        if "googleusercontent.com" in url or "google.com" in url:
            return True  # validate size after download instead
        try:
            resp = requests.head(url, timeout=10, allow_redirects=True)
            length = int(resp.headers.get("Content-Length", 0))
            return length > config.IMAGE_MIN_SIZE_KB * 1024
        except Exception:
            return True  # can't tell — allow it and verify after download

    # -- download helper -----------------------------------------
    def _download(self, url: str, dest: Path) -> Path:
        dest.parent.mkdir(parents=True, exist_ok=True)

        # For Google-hosted images we must forward the browser's session cookies
        session = requests.Session()
        if "googleusercontent.com" in url or "google.com" in url:
            driver = self._get_driver()
            for cookie in driver.get_cookies():
                session.cookies.set(cookie["name"], cookie["value"])

        resp = session.get(url, timeout=60, stream=True)
        resp.raise_for_status()

        with open(dest, "wb") as f:
            for chunk in resp.iter_content(8192):
                f.write(chunk)

        size_kb = dest.stat().st_size / 1024
        if size_kb < config.IMAGE_MIN_SIZE_KB:
            dest.unlink()
            raise ValueError(
                f"Downloaded image too small ({size_kb:.0f} KB) - likely a thumbnail."
            )

        logger.info("Image saved -> %s  (%.0f KB)", dest.name, size_kb)
        return dest

    # -- public API ----------------------------------------------
    def generate_images(
        self, prompts: list[str], output_dir: str | Path
    ) -> list[Path]:
        """
        Generate & download one image per prompt.
        Returns a list of local file paths.
        """
        output_dir = Path(output_dir)
        driver = self._get_driver()
        driver.get(config.IMAGE_CHAT_URL)
        time.sleep(4)

        paths: list[Path] = []
        for idx, scene in enumerate(prompts, 1):
            full_prompt = IMAGE_PROMPT_TEMPLATE.format(scene_description=scene)

            # ── CRITICAL: snapshot BEFORE sending so we detect only NEW images ──
            baseline_urls = self._get_all_image_urls()
            logger.info(
                "Image %d/%d - baseline %d images in DOM, sending prompt...",
                idx, len(prompts), len(baseline_urls),
            )

            self._send_image_prompt(full_prompt)
            url = self._poll_image_url(baseline_urls)
            dest = output_dir / f"scene_{idx}.png"
            self._download(url, dest)
            paths.append(dest)

            # Brief pause before next prompt
            time.sleep(3)

        return paths

    # -- DB-aware method -----------------------------------------
    def process(self, video: Video) -> Video:
        """Generate all images for a Video row, advance status to VISUALS."""
        prompts = json.loads(video.image_prompts)
        out_dir = config.OUTPUT_DIR / f"video_{video.id}" / "images"
        paths = self.generate_images(prompts, out_dir)

        session = get_session()
        try:
            v = session.get(Video, video.id)
            v.image_paths = json.dumps([str(p) for p in paths])
            v.status = Status.VISUALS
            session.commit()
            session.refresh(v)
            logger.info("Video %d -> status VISUALS (%d images)", v.id, len(paths))
            return v
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
