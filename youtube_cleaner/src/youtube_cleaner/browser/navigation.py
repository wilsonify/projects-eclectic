"""High-level YouTube page navigation helpers."""

from __future__ import annotations

import logging
import re
from typing import Any

from youtube_cleaner.constants import (
    GOOGLE_MY_ACTIVITY,
    YOUTUBE_HISTORY,
    YOUTUBE_HOME,
    YOUTUBE_SUBSCRIPTIONS,
)
from youtube_cleaner.utils.rate_limit import rate_limit_sleep

log = logging.getLogger(__name__)


def _dismiss_consent(page: Any) -> None:
    """Dismiss YouTube/Google cookie consent dialogs if present."""
    try:
        for selector in [
            "button:has-text('Accept all')",
            "button:has-text('Reject all')",
            "button:has-text('I agree')",
            "tp-yt-paper-dialog button[aria-label*='Accept']",
            "form[action*='consent'] button",
        ]:
            btn = page.locator(selector).first
            if btn.is_visible(timeout=2000):
                btn.click()
                log.info("Dismissed consent dialog.")
                page.wait_for_load_state("domcontentloaded")
                return
    except Exception:
        pass


def goto_home(page: Any, rate_limit: float) -> None:
    """Navigate to the YouTube homepage."""
    page.goto(YOUTUBE_HOME, wait_until="domcontentloaded")
    _dismiss_consent(page)
    rate_limit_sleep(rate_limit)


def goto_history(page: Any, rate_limit: float) -> None:
    """Navigate to the YouTube watch history page."""
    page.goto(YOUTUBE_HISTORY, wait_until="domcontentloaded")
    _dismiss_consent(page)
    rate_limit_sleep(rate_limit)


def goto_subscriptions(page: Any, rate_limit: float) -> None:
    """Navigate to the YouTube subscriptions/channels page."""
    page.goto(YOUTUBE_SUBSCRIPTIONS, wait_until="domcontentloaded")
    rate_limit_sleep(rate_limit)


def goto_my_activity(page: Any, rate_limit: float) -> None:
    """Navigate to Google My Activity for YouTube."""
    page.goto(GOOGLE_MY_ACTIVITY, wait_until="domcontentloaded")
    rate_limit_sleep(rate_limit)


def goto_search(page: Any, query: str, rate_limit: float) -> None:
    """Navigate to YouTube search results for *query*."""
    from urllib.parse import quote_plus

    url = f"{YOUTUBE_HOME}/results?search_query={quote_plus(query)}"
    page.goto(url, wait_until="domcontentloaded")
    rate_limit_sleep(rate_limit)


def is_logged_in(page: Any) -> bool:
    """Heuristic check: is the user currently logged in to YouTube?"""
    try:
        avatar = page.locator("button#avatar-btn, img.yt-spec-avatar-shape__avatar")
        return avatar.first.is_visible(timeout=3000)
    except Exception:
        return False


def ensure_logged_in(page: Any, rate_limit: float) -> None:
    """Navigate to YouTube and check login status; warn if not logged in."""
    goto_home(page, rate_limit)
    if not is_logged_in(page):
        log.warning(
            "You do not appear to be logged in. "
            "Run 'youtube-cleaner setup' to save a login session."
        )
