"""Positive recommendation training — search, watch, and like curated topics."""

from __future__ import annotations

import logging
import random
import time
from typing import Any

from playwright.sync_api import sync_playwright

from youtube_cleaner.browser.driver import role_click, safe_click
from youtube_cleaner.browser.navigation import ensure_logged_in, goto_search
from youtube_cleaner.browser.session import load_session_context, save_context_state
from youtube_cleaner.browser.ux import (
    move_and_click,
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
from youtube_cleaner.constants import DEFAULT_SPEED
from youtube_cleaner.models.dataclasses import FeedMetrics
from youtube_cleaner.utils.rate_limit import rate_limit_sleep
from youtube_cleaner.utils.retry import retry_browser_action
from youtube_cleaner.utils.topics import expand_topics

log = logging.getLogger(__name__)


def _confirm_operation(prompt: str, assume_yes: bool) -> bool:
    if assume_yes:
        log.info("Auto-confirm enabled (--yes). Proceeding with: %s", prompt)
        return True
    answer = input(f"{prompt} [y/N]: ").strip().lower()
    return answer in {"y", "yes"}


def train_positive(
    *,
    topics: list[str],
    max_per_topic: int = 3,
    assume_yes: bool = False,
    dry_run: bool = False,
    headless: bool = False,
    rate_limit_seconds: float = 1.5,
    metrics: FeedMetrics,
    expand: bool = True,
    speed: str = DEFAULT_SPEED,
) -> None:
    """Search for curated topics, watch briefly, and like videos."""
    if not topics:
        log.info("No training topics provided.")
        return
    if not _confirm_operation(
        "Train positive by watching & liking curated topics?", assume_yes
    ):
        log.info("Aborted by user.")
        return

    all_topics = expand_topics(topics) if expand else topics

    narrate(f"Starting positive training — {len(all_topics)} topics, up to {max_per_topic} videos each")
    if dry_run:
        narrate("[dim](dry-run mode — no changes will be made)[/dim]")

    total_expected = len(all_topics) * max_per_topic

    with sync_playwright() as p:
        browser, context, page = load_session_context(p, headless=headless)

        try:
            narrate_step("Checking login status")
            ensure_logged_in(page, rate_limit_seconds)

            for topic_idx, topic in enumerate(all_topics, 1):
                narrate(f"Topic {topic_idx}/{len(all_topics)}: [bold]{topic}[/bold]")
                update_overlay(
                    page, f"Training: {topic}",
                    metrics.positive_signals, total_expected,
                    extra=f"Topic {topic_idx}/{len(all_topics)}",
                )
                try:
                    _train_topic(
                        page, topic, max_per_topic, dry_run,
                        rate_limit_seconds, metrics, speed,
                    )
                except Exception as exc:
                    narrate_error(f"Topic '{topic}' failed: {exc} — restarting browser")
                    screenshot_on_failure(page, f"topic_{topic_idx}")
                    try:
                        save_context_state(context)
                        context.close()
                    except Exception:
                        pass
                    browser, context, page = load_session_context(p, headless=headless)
                    ensure_logged_in(page, rate_limit_seconds)

            remove_overlay(page)
            narrate_success(f"Training complete — sent {metrics.positive_signals} positive signals")
        finally:
            try:
                save_context_state(context)
                context.close()
            except Exception:
                pass


def _train_topic(
    page: Any,
    topic: str,
    max_videos: int,
    dry_run: bool,
    rate_limit_seconds: float,
    metrics: FeedMetrics,
    speed: str = DEFAULT_SPEED,
) -> None:
    """Search *topic*, click top results, watch 25-45 s, and like."""
    narrate_step(f"Searching for: {topic}")
    goto_search(page, topic, rate_limit_seconds)

    links = page.locator("ytd-video-renderer a#video-title")
    count = min(links.count(), max_videos)
    hrefs: list[tuple[str, str]] = []
    for i in range(count):
        link = links.nth(i)
        href = link.get_attribute("href")
        try:
            title = link.inner_text(timeout=2000).strip()[:60]
        except Exception:
            title = href or "unknown"
        if href and "/watch?" in href:
            hrefs.append((href, title))

    if not hrefs:
        narrate_warning(f"No video results found for '{topic}'")
        return

    narrate_step(f"Found {len(hrefs)} videos to train on")

    for vid_idx, (href, title) in enumerate(hrefs, 1):
        if dry_run:
            narrate_step(f"[DRY-RUN] Would watch & like: {title}")
            metrics.positive_signals += 1
            print_progress(metrics.positive_signals, max_videos * 2, "Training")
            continue

        try:
            narrate_step(f"Opening video {vid_idx}/{len(hrefs)}: {title}")
            full_url = (
                f"https://www.youtube.com{href}"
                if href.startswith("/")
                else href
            )
            page.goto(full_url, wait_until="domcontentloaded")
            rate_limit_sleep(rate_limit_seconds)

            watch_seconds = random.randint(25, 45)
            narrate_step(f"Watching for {watch_seconds}s", detail=title)
            update_overlay(
                page, f"Watching: {title}",
                0, watch_seconds,
                extra="Training positive signal",
            )

            # Update overlay during watch to show countdown
            for elapsed in range(watch_seconds):
                time.sleep(1)
                if elapsed % 5 == 4:  # Update every 5 seconds
                    update_overlay(
                        page, f"Watching: {title}",
                        elapsed + 1, watch_seconds,
                        extra=f"{watch_seconds - elapsed - 1}s remaining",
                    )

            narrate_step("Clicking like button")

            def _click_like() -> bool:
                # Try role-based first
                try:
                    btn = page.get_by_role("button", name=lambda n: n and "like this video" in n.lower()).first
                    if btn.is_visible(timeout=2000):
                        move_and_click(page, btn, speed, description="Liking video")
                        return True
                except Exception:
                    pass
                # CSS fallback
                for sel in [
                    "button[aria-label*='like this video' i]",
                    "ytd-toggle-button-renderer:first-of-type button",
                    "#top-level-buttons-computed ytd-toggle-button-renderer:first-child button",
                ]:
                    loc = page.locator(sel).first
                    try:
                        if loc.is_visible(timeout=2000):
                            move_and_click(page, loc, speed, description="Liking video (fallback)")
                            return True
                    except Exception:
                        continue
                return False

            liked = retry_browser_action(_click_like)
            if liked:
                metrics.positive_signals += 1
                narrate_success(f"Liked: {title}")
            else:
                narrate_warning(f"Could not find Like button for: {title}")

        except Exception as exc:
            narrate_error(f"Error training on {title}: {exc}")
            screenshot_on_failure(page, "training")

        rate_limit_sleep(rate_limit_seconds)
