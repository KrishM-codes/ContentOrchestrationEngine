"""
engines/brain.py - The Brain Engine (Script & Topic Generator).

Uses Selenium to interact with a persistent Gemini chat for:
  A) Generating a new trending Stoic topic.
  B) Writing a full script (quote + elaboration + image prompts).
"""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

import config
from database import Video, Status, get_session, get_last_n_titles
from engines.browser import create_driver, send_message, poll_response
from prompts import TOPIC_SYSTEM, SCRIPT_SYSTEM

logger = logging.getLogger(__name__)


class BrainEngine:
    """Selenium-based Gemini scriptwriter."""

    # -- lifecycle -----------------------------------------------
    def __init__(self):
        self.driver = None

    def _get_driver(self):
        """Create (or reuse) a Chrome instance attached to the user profile."""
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

    # -- Gemini interaction --------------------------------------
    def _send_message(self, url: str, message: str) -> str:
        """
        Navigate to *url*, type *message* into the Gemini chat input,
        send it, and return the last response text.
        """
        driver = self._get_driver()
        driver.get(url)
        time.sleep(4)  # let the chat fully hydrate

        send_message(driver, message)

        logger.info("Message sent - waiting for Gemini response...")
        return poll_response(driver)

    # -- JSON extraction -----------------------------------------
    @staticmethod
    def _extract_json(text: str) -> dict[str, Any]:
        """Pull a JSON object out of Gemini's response (strip markdown fences)."""
        # Remove ```json ... ``` wrappers
        cleaned = re.sub(r"```(?:json)?", "", text).strip()
        cleaned = cleaned.strip("`").strip()

        # Find the outermost { ... }
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end == -1:
            raise ValueError(f"No JSON object found in response:\n{text[:300]}")

        return json.loads(cleaned[start : end + 1])

    # -- public API ----------------------------------------------
    def generate_topic(self) -> dict[str, str]:
        """
        Ask Gemini, via the Script chat, for one new trending Stoic topic.
        Returns dict with keys: topic, hook, reasoning.
        """
        recent = get_last_n_titles(5)
        recent_block = "\n".join(f"  - {t}" for t in recent) if recent else "(none yet)"

        prompt = TOPIC_SYSTEM.format(recent_titles=recent_block)
        raw = self._send_message(config.SCRIPT_CHAT_URL, prompt)
        data = self._extract_json(raw)

        required = {"topic", "hook", "reasoning"}
        if not required.issubset(data.keys()):
            raise ValueError(f"Topic JSON missing keys: {required - data.keys()}")

        logger.info("Topic generated: %s", data["topic"])
        return data

    def generate_script(self, topic: str) -> dict[str, Any]:
        """
        Ask Gemini to write a full script for the given topic.
        Returns dict with keys: title, quote, elaboration, image_prompts.
        """
        prompt = SCRIPT_SYSTEM.format(topic=topic)
        raw = self._send_message(config.SCRIPT_CHAT_URL, prompt)
        data = self._extract_json(raw)

        required = {"title", "quote", "elaboration", "image_prompts", "hook", "cta", "description", "tags"}
        if not required.issubset(data.keys()):
            raise ValueError(f"Script JSON missing keys: {required - data.keys()}")

        if not isinstance(data["image_prompts"], list) or len(data["image_prompts"]) < 3:
            raise ValueError("image_prompts must be a list with at least 3 entries.")

        logger.info("Script ready - title: %s", data["title"])
        return data

    # -- DB-aware convenience methods ----------------------------
    def create_new_project(self) -> Video:
        """Generate topic + script and persist a new Video row."""
        topic_data = self.generate_topic()
        script_data = self.generate_script(topic_data["topic"])

        session = get_session()
        try:
            video = Video(
                topic=topic_data["topic"],
                title=script_data["title"],
                quote=script_data["quote"],
                elaboration=script_data["elaboration"],
                image_prompts=json.dumps(script_data["image_prompts"]),
                script_json=json.dumps(script_data),
                status=Status.SCRIPT,
            )
            session.add(video)
            session.commit()
            session.refresh(video)
            logger.info("New project created - id=%d", video.id)
            return video
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def write_script_for(self, video: Video) -> Video:
        """Generate a script for an existing topic-only project."""
        script_data = self.generate_script(video.topic)

        session = get_session()
        try:
            v = session.get(Video, video.id)
            v.title = script_data["title"]
            v.quote = script_data["quote"]
            v.elaboration = script_data["elaboration"]
            v.image_prompts = json.dumps(script_data["image_prompts"])
            v.script_json = json.dumps(script_data)
            v.status = Status.SCRIPT
            session.commit()
            session.refresh(v)
            return v
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
