"""Recommendation dismissal — mark videos as 'Not interested'."""

from __future__ import annotations

import logging
import re
from typing import Any

from playwright.sync_api import sync_playwright

from youtube_cleaner.browser.navigation import goto_home
from youtube_cleaner.browser.session import load_session_context, save_context_state
from youtube_cleaner.browser.ux import (
    highlight_element,
    move_and_click,
    move_and_hover,
    narrate,
    narrate_error,
    narrate_step,
    narrate_success,
    narrate_warning,
    print_progress,
    remove_overlay,
    screenshot_on_failure,
    smooth_scroll,
    update_overlay,
)
from youtube_cleaner.cache.storage import load_seen_videos, save_seen_videos
from youtube_cleaner.constants import DEFAULT_SPEED
from youtube_cleaner.models.dataclasses import FeedMetrics
from youtube_cleaner.utils.rate_limit import rate_limit_sleep
from youtube_cleaner.utils.retry import retry_browser_action

log = logging.getLogger(__name__)


def _confirm_operation(prompt: str, assume_yes: bool) -> bool:
    if assume_yes:
        log.info("Auto-confirm enabled (--yes). Proceeding with: %s", prompt)
        return True
    answer = input(f"{prompt} [y/N]: ").strip().lower()
    return answer in {"y", "yes"}


def train_feed(
    *,
    max_videos: int,
    dont_recommend_channel: bool = False,
    assume_yes: bool = False,
    dry_run: bool = False,
    headless: bool = False,
    rate_limit_seconds: float = 1.5,
    metrics: FeedMetrics,
    speed: str = DEFAULT_SPEED,
) -> None:
    """Iterate homepage cards and dismiss recommendations.

    Skips videos already in the seen-videos cache.
    """
    if not _confirm_operation(
        "Train feed by marking recommendations as Not interested?",
        assume_yes,
    ):
        log.info("Aborted by user.")
        return

    seen = load_seen_videos()

    narrate(f"Starting feed cleanup — will dismiss up to {max_videos} recommendations")
    if dry_run:
        narrate("[dim](dry-run mode — no changes will be made)[/dim]")

    with sync_playwright() as p:
        browser, context, page = load_session_context(p, headless=headless)

        try:
            narrate_step("Navigating to YouTube homepage")
            goto_home(page, rate_limit_seconds)
            # Wait for cards to render.
            narrate_step("Waiting for video cards to load")
            page.wait_for_selector("ytd-rich-item-renderer", timeout=15000)

            update_overlay(page, "Cleaning feed", 0, max_videos)

            while metrics.recommendations_hidden < max_videos:
                cards = page.locator("ytd-rich-item-renderer")
                count = cards.count()
                if count == 0:
                    narrate_step("No cards visible, scrolling to load more")
                    smooth_scroll(page, 2500, speed, description="Scrolling for more videos")
                    rate_limit_sleep(rate_limit_seconds)
                    continue

                consecutive_failures = 0
                for i in range(count):
                    if consecutive_failures >= 5:
                        narrate_warning("Several cards failed in a row, scrolling past them")
                        break
                    card = cards.nth(i)
                    try:
                        thumb = card.locator("a#thumbnail, a#video-title-link, a[href*='/watch']").first
                        href = thumb.get_attribute("href", timeout=3000) or ""
                    except Exception:
                        continue
                    key = href.split("&", 1)[0]
                    if not key or key in seen:
                        continue

                    video_id = key.split("v=")[-1] if "v=" in key else key
                    if video_id in seen:
                        continue

                    seen.add(video_id)

                    # Try to get the video title for narration.
                    try:
                        title_el = card.locator("a#video-title, yt-formatted-string#video-title").first
                        video_title = title_el.inner_text(timeout=2000).strip()[:60]
                    except Exception:
                        video_title = video_id

                    if dry_run:
                        narrate_step(f"[DRY-RUN] Would dismiss: {video_title}")
                        metrics.recommendations_hidden += 1
                        update_overlay(page, "Cleaning feed (dry run)", metrics.recommendations_hidden, max_videos)
                        print_progress(metrics.recommendations_hidden, max_videos, "Feed cleanup")
                        if metrics.recommendations_hidden >= max_videos:
                            break
                        continue

                    try:
                        # Scroll card into view and hover to reveal the menu.
                        move_and_hover(
                            page, card, speed,
                            description=f"Hovering over: {video_title}",
                        )
                        rate_limit_sleep(rate_limit_seconds * 0.3)

                        def _click_menu() -> None:
                            for sel in [
                                "button#button",
                                "yt-icon-button#button",
                                "ytd-menu-renderer button",
                            ]:
                                loc = card.locator(sel).first
                                try:
                                    if loc.is_visible(timeout=1500):
                                        move_and_click(
                                            page, loc, speed,
                                            description="Opening card menu",
                                        )
                                        return
                                except Exception:
                                    continue
                            # Fallback: role-based.
                            btn = card.get_by_role(
                                "button",
                                name=re.compile("Action menu|More actions", re.I),
                            ).first
                            move_and_click(page, btn, speed, description="Opening card menu (fallback)")

                        retry_browser_action(_click_menu)
                        rate_limit_sleep(rate_limit_seconds * 0.5)

                        def _click_not_interested() -> None:
                            for sel in [
                                "tp-yt-paper-listbox ytd-menu-service-item-renderer:has-text('Not interested')",
                                "ytd-menu-service-item-renderer:has-text('Not interested')",
                            ]:
                                loc = page.locator(sel).first
                                try:
                                    if loc.is_visible(timeout=2000):
                                        move_and_click(
                                            page, loc, speed,
                                            description="Clicking 'Not interested'",
                                        )
                                        return
                                except Exception:
                                    continue
                            menuitem = page.get_by_role(
                                "menuitem",
                                name=re.compile("Not interested", re.I),
                            ).first
                            move_and_click(page, menuitem, speed, description="Clicking 'Not interested' (fallback)")

                        retry_browser_action(_click_not_interested)
                        metrics.recommendations_hidden += 1
                        consecutive_failures = 0

                        narrate_success(f"Dismissed ({metrics.recommendations_hidden}/{max_videos}): {video_title}")
                        update_overlay(
                            page, "Cleaning feed",
                            metrics.recommendations_hidden, max_videos,
                            extra=f"Last: {video_title}",
                        )
                        print_progress(metrics.recommendations_hidden, max_videos, "Feed cleanup")

                        if dont_recommend_channel:
                            rate_limit_sleep(rate_limit_seconds * 0.5)
                            retry_browser_action(_click_menu)
                            rate_limit_sleep(rate_limit_seconds * 0.3)
                            try:
                                loc = page.locator(
                                    "ytd-menu-service-item-renderer:has-text('Don')"
                                ).first
                                move_and_click(page, loc, speed, description="Blocking channel")
                            except Exception:
                                btn = page.get_by_role(
                                    "menuitem",
                                    name=re.compile("Don.t recommend channel", re.I),
                                ).first
                                move_and_click(page, btn, speed, description="Blocking channel (fallback)")
                            narrate_success("Also blocked channel recommendations")
                    except Exception as exc:
                        consecutive_failures += 1
                        narrate_error(f"Could not process card: {exc}")
                        screenshot_on_failure(page, "recommendation")

                    rate_limit_sleep(rate_limit_seconds)
                    if metrics.recommendations_hidden >= max_videos:
                        break

                narrate_step("Scrolling to load more video cards")
                smooth_scroll(page, 3000, speed)
                rate_limit_sleep(rate_limit_seconds)

            remove_overlay(page)
            narrate_success(f"Feed cleanup complete — dismissed {metrics.recommendations_hidden} recommendations")
        finally:
            save_seen_videos(seen)
            save_context_state(context)
            context.close()
