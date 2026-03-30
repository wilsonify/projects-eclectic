"""Playwright browser helpers — click utilities and browser lifecycle.

Provides stable, role-based click helpers with optional visual UX
(cursor movement, highlights) when a speed preset is provided.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

log = logging.getLogger(__name__)


def safe_click(
    page: Any,
    selectors: list[str],
    timeout_ms: int = 3000,
    speed: str | None = None,
    description: str = "",
) -> bool:
    """Try multiple CSS selectors and click the first visible match.

    If *speed* is provided, uses animated cursor and highlight via UX helpers.
    """
    for selector in selectors:
        locator = page.locator(selector)
        try:
            if locator.first.is_visible(timeout=timeout_ms):
                if speed:
                    from youtube_cleaner.browser.ux import move_and_click
                    move_and_click(page, locator.first, speed, description=description)
                else:
                    locator.first.click()
                return True
        except PlaywrightTimeoutError:
            continue
        except Exception:
            continue
    return False


def role_click(
    page: Any,
    role: str,
    name_pattern: str,
    timeout_ms: int = 3000,
    speed: str | None = None,
    description: str = "",
) -> bool:
    """Click the first element matching a Playwright role + name regex.

    If *speed* is provided, uses animated cursor and highlight via UX helpers.
    """
    try:
        loc = page.get_by_role(role, name=re.compile(name_pattern, re.I)).first
        loc.wait_for(state="visible", timeout=timeout_ms)
        if speed:
            from youtube_cleaner.browser.ux import move_and_click
            move_and_click(page, loc, speed, description=description)
        else:
            loc.click()
        return True
    except Exception:
        return False
