"""
engines/browser.py — Shared Selenium browser factory.

Provides a single Chrome instance manager that both Brain and Eyes engines
can use.  Uses undetected-chromedriver for stealth, with robust fallback
to standard selenium if needed.
"""

from __future__ import annotations

import logging
import re
import time
import subprocess
import os

import pyperclip
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

import config

logger = logging.getLogger(__name__)


def _kill_existing_chrome():
    """Kill any Chrome processes that might be locking the profile."""
    try:
        # Windows
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/IM", "chrome.exe"],
                capture_output=True, timeout=10,
            )
            subprocess.run(
                ["taskkill", "/F", "/IM", "chromedriver.exe"],
                capture_output=True, timeout=10,
            )
        else:
            subprocess.run(["pkill", "-f", "chrome"], capture_output=True, timeout=10)
            subprocess.run(["pkill", "-f", "chromedriver"], capture_output=True, timeout=10)
        time.sleep(2)
    except Exception as e:
        logger.debug("kill_existing_chrome: %s", e)


def create_driver(headless: bool = False, kill_existing: bool = True):
    """
    Create a Chrome WebDriver connected to the user's persistent profile.

    Tries undetected-chromedriver first (better stealth), falls back to
    standard selenium Chrome driver.

    Parameters
    ----------
    headless : bool
        Run headless (not recommended for Gemini which may detect it).
    kill_existing : bool
        Kill existing Chrome instances first to avoid profile lock.

    Returns
    -------
    selenium.webdriver.Chrome (or undetected_chromedriver.Chrome)
    """
    if kill_existing:
        logger.info("Closing any existing Chrome instances…")
        _kill_existing_chrome()

    # ── Try undetected-chromedriver first ──
    try:
        import undetected_chromedriver as uc

        options = uc.ChromeOptions()
        options.add_argument(f"--user-data-dir={config.CHROME_PROFILE_DIR}")
        options.add_argument("--profile-directory=Default")
        options.add_argument("--no-first-run")
        options.add_argument("--no-default-browser-check")
        options.add_argument("--disable-popup-blocking")
        options.add_argument("--disable-extensions-except=")
        options.add_argument("--remote-allow-origins=*")
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-dev-shm-usage")
        if headless:
            options.add_argument("--headless=new")

        driver = uc.Chrome(options=options, version_main=None)
        driver.set_page_load_timeout(config.PAGE_LOAD_TIMEOUT)
        logger.info("Browser started (undetected-chromedriver).")
        return driver

    except Exception as exc:
        logger.warning("undetected-chromedriver failed (%s), trying standard selenium…", exc)

    # ── Fallback: standard Selenium ──
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options

    opts = Options()
    opts.add_argument(f"--user-data-dir={config.CHROME_PROFILE_DIR}")
    opts.add_argument("--profile-directory=Default")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument("--no-first-run")
    opts.add_argument("--no-default-browser-check")
    opts.add_argument("--disable-popup-blocking")
    opts.add_argument("--remote-allow-origins=*")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--no-sandbox")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    if headless:
        opts.add_argument("--headless=new")

    driver = webdriver.Chrome(options=opts)
    driver.set_page_load_timeout(config.PAGE_LOAD_TIMEOUT)
    logger.info("Browser started (standard selenium).")
    return driver


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Common DOM interaction helpers
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# Selectors for the Gemini chat input — ordered by specificity
INPUT_SELECTORS = [
    "div.ql-editor[contenteditable='true']",
    "rich-textarea .ql-editor",
    "div[contenteditable='true'][aria-label*='prompt']",
    "div.input-area [contenteditable='true']",
    ".text-input-field_textarea",
    "div[contenteditable='true']",
]

# Selectors for the Send button
SEND_SELECTORS = [
    "button[aria-label*='Send']",
    "button[aria-label*='send']",
    "button.send-button",
    "button[mattooltip='Send message']",
    ".send-button-container button",
]

# Selectors for the response area
RESPONSE_SELECTORS = [
    "message-content .markdown",
    "model-response message-content",
    ".response-container .markdown",
    "message-content",
    ".model-response-text",
]


def find_chat_input(driver, timeout: int | None = None):
    """Locate and return the chat input element."""
    timeout = timeout or config.ELEMENT_WAIT
    wait = WebDriverWait(driver, timeout)

    for sel in INPUT_SELECTORS:
        try:
            el = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, sel)))
            if el:
                return el
        except Exception:
            continue

    raise RuntimeError(
        "Could not locate Gemini chat input. "
        "Make sure you're logged into Gemini in the Chrome profile."
    )


def _strip_non_bmp(text: str) -> str:
    """Remove surrogate-pair (non-BMP) characters that break ChromeDriver send_keys."""
    return re.sub(r"[\U00010000-\U0010FFFF]", "", text)


def _paste_via_clipboard(driver, input_el, text: str) -> bool:
    """
    Primary insertion strategy: copy *text* to the OS clipboard then
    paste it into the focused element with Ctrl+V.

    Completely bypasses ChromeDriver's BMP-only send_keys restriction,
    so any Unicode (emoji, arrows, special symbols) works perfectly.

    Returns True on success, False if pyperclip is unavailable.
    """
    try:
        pyperclip.copy(text)
        input_el.click()
        time.sleep(0.2)
        # Select-all first to clear any existing content, then paste
        ActionChains(driver).key_down(Keys.CONTROL).send_keys("a").key_up(Keys.CONTROL).perform()
        time.sleep(0.1)
        ActionChains(driver).key_down(Keys.CONTROL).send_keys("v").key_up(Keys.CONTROL).perform()
        time.sleep(0.5)
        return True
    except Exception as exc:
        logger.debug("Clipboard paste failed: %s", exc)
        return False


def send_message(driver, message: str):
    """Type a message into the Gemini input and press Send.

    Uses clipboard paste (Ctrl+V) as the primary strategy to avoid
    ChromeDriver's 'BMP characters only' restriction with send_keys.
    Falls back to send_keys with non-BMP chars stripped.
    """
    input_el = find_chat_input(driver)

    # ── Strategy 1: clipboard paste (handles all Unicode) ──
    success = _paste_via_clipboard(driver, input_el, message)

    if not success:
        # ── Strategy 2: send_keys with non-BMP chars stripped ──
        logger.debug("Falling back to send_keys with BMP sanitisation.")
        safe_text = _strip_non_bmp(message)
        input_el.click()
        time.sleep(0.2)
        input_el.clear()
        time.sleep(0.1)
        for line in safe_text.split("\n"):
            input_el.send_keys(line)
            input_el.send_keys(Keys.SHIFT, Keys.ENTER)
        time.sleep(0.3)

    # ── Click Send button ──
    time.sleep(0.5)   # small pause so Gemini registers the text
    for sel in SEND_SELECTORS:
        try:
            btn = driver.find_element(By.CSS_SELECTOR, sel)
            btn.click()
            logger.debug("Sent via button: %s", sel)
            return
        except Exception:
            continue

    # ── Fallback: press Enter ──
    input_el.send_keys(Keys.ENTER)
    logger.debug("Sent via Enter key fallback.")


def poll_response(driver, initial_wait: float = 8.0) -> str:
    """
    Wait for Gemini to finish generating and return the last response text.
    Polls until the text stabilises for ~12 seconds.
    """
    time.sleep(initial_wait)

    prev_text = ""
    stable_count = 0

    for _ in range(90):  # max ~4.5 min
        for sel in RESPONSE_SELECTORS:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, sel)
                if elements:
                    current = elements[-1].text.strip()
                    if current and current != prev_text:
                        prev_text = current
                        stable_count = 0
                        break
                    elif current == prev_text and current:
                        stable_count += 1
                        break
            except Exception:
                continue

        if stable_count >= 4:  # stable for ~12 s
            break
        time.sleep(config.POLL_INTERVAL)

    if not prev_text:
        raise RuntimeError("No response received from Gemini.")

    logger.info("Gemini response captured (%d chars).", len(prev_text))
    return prev_text
