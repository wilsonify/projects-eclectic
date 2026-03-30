"""Watch and search history cleanup via browser automation."""

from __future__ import annotations

import logging
from typing import Any

from playwright.sync_api import sync_playwright

from youtube_cleaner.browser.driver import role_click, safe_click
from youtube_cleaner.browser.navigation import (
    ensure_logged_in,
    goto_history,
    goto_my_activity,
)
from youtube_cleaner.browser.session import load_session_context, save_context_state
from youtube_cleaner.browser.ux import (
    move_and_click,
    narrate,
    narrate_error,
    narrate_step,
    narrate_success,
    narrate_warning,
    remove_overlay,
    screenshot_on_failure,
    update_overlay,
)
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


def clean_history(
    *,
    delete_watch: bool = True,
    delete_search: bool = True,
    assume_yes: bool = False,
    dry_run: bool = False,
    headless: bool = False,
    rate_limit_seconds: float = 1.5,
    metrics: FeedMetrics,
    speed: str = DEFAULT_SPEED,
) -> None:
    """Delete watch / search history via browser automation."""
    if not delete_watch and not delete_search:
        log.info("No history operation requested.")
        return

    if not _confirm_operation("Delete selected history data?", assume_yes):
        log.info("Aborted by user.")
        return

    parts = []
    if delete_watch:
        parts.append("watch")
    if delete_search:
        parts.append("search")
    narrate(f"Starting history cleanup — deleting: {', '.join(parts)}")
    if dry_run:
        narrate("[dim](dry-run mode — no changes will be made)[/dim]")

    with sync_playwright() as p:
        browser, context, page = load_session_context(p, headless=headless)

        try:
            narrate_step("Checking login status")
            ensure_logged_in(page, rate_limit_seconds)

            if delete_watch:
                _delete_watch_history(page, dry_run, rate_limit_seconds, metrics, speed)

            if delete_search:
                _delete_search_history(page, dry_run, rate_limit_seconds, metrics, speed)

            remove_overlay(page)
            narrate_success("History cleanup complete")
        finally:
            save_context_state(context)
            context.close()


def _delete_watch_history(
    page: Any,
    dry_run: bool,
    rate_limit_seconds: float,
    metrics: FeedMetrics,
    speed: str = DEFAULT_SPEED,
) -> None:
    narrate_step("Cleaning watch history")
    if dry_run:
        narrate_step("[DRY-RUN] Would delete all watch history")
        return

    narrate_step("Navigating to history page")
    goto_history(page, rate_limit_seconds)
    update_overlay(page, "Clearing watch history", 0, 2, extra="Finding clear button")

    def _click_clear_watch() -> bool:
        # Try role-based first
        try:
            btn = page.get_by_role("button", name=lambda n: n and "clear all watch history" in n.lower()).first
            if btn.is_visible(timeout=3000):
                move_and_click(page, btn, speed, description="Clicking 'Clear all watch history'")
                return True
        except Exception:
            pass
        # CSS fallback
        for sel in [
            "yt-formatted-string:has-text('Clear all watch history')",
            "button:has-text('Clear all watch history')",
            "tp-yt-paper-button:has-text('Clear all watch history')",
        ]:
            loc = page.locator(sel).first
            try:
                if loc.is_visible(timeout=3000):
                    move_and_click(page, loc, speed, description="Clicking 'Clear all watch history'")
                    return True
            except Exception:
                continue
        return False

    clicked = retry_browser_action(_click_clear_watch)
    if not clicked:
        narrate_warning("Watch history button not found — YouTube UI may have changed")
        screenshot_on_failure(page, "watch_history")
        return

    update_overlay(page, "Clearing watch history", 1, 2, extra="Confirming deletion")

    def _confirm_clear_watch() -> bool:
        try:
            btn = page.get_by_role("button", name=lambda n: n and ("clear watch history" in n.lower() or "confirm" in n.lower())).first
            if btn.is_visible(timeout=3000):
                move_and_click(page, btn, speed, description="Confirming watch history deletion")
                return True
        except Exception:
            pass
        for sel in [
            "button:has-text('Clear watch history')",
            "tp-yt-paper-button:has-text('Clear watch history')",
            "button:has-text('Confirm')",
        ]:
            loc = page.locator(sel).first
            try:
                if loc.is_visible(timeout=3000):
                    move_and_click(page, loc, speed, description="Confirming watch history deletion")
                    return True
            except Exception:
                continue
        return False

    confirmed = retry_browser_action(_confirm_clear_watch)
    if confirmed:
        metrics.history_entries_deleted += 1
        narrate_success("Watch history cleared")
    else:
        narrate_warning("Watch history confirmation button not found")
        screenshot_on_failure(page, "watch_history_confirm")


def _delete_search_history(
    page: Any,
    dry_run: bool,
    rate_limit_seconds: float,
    metrics: FeedMetrics,
    speed: str = DEFAULT_SPEED,
) -> None:
    narrate_step("Cleaning search history")
    if dry_run:
        narrate_step("[DRY-RUN] Would delete all search history")
        return

    narrate_step("Navigating to Google My Activity")
    goto_my_activity(page, rate_limit_seconds)
    update_overlay(page, "Clearing search history", 0, 3, extra="Finding delete button")

    def _click_delete() -> bool:
        try:
            btn = page.get_by_role("button", name=lambda n: n and "delete" in n.lower()).first
            if btn.is_visible(timeout=3000):
                move_and_click(page, btn, speed, description="Clicking 'Delete'")
                return True
        except Exception:
            pass
        for sel in [
            "button:has-text('Delete')",
            "div[role='button']:has-text('Delete')",
        ]:
            loc = page.locator(sel).first
            try:
                if loc.is_visible(timeout=3000):
                    move_and_click(page, loc, speed, description="Clicking 'Delete'")
                    return True
            except Exception:
                continue
        return False

    opened = retry_browser_action(_click_delete)
    if not opened:
        narrate_warning("Search history delete controls not found")
        screenshot_on_failure(page, "search_history")
        return

    rate_limit_sleep(rate_limit_seconds)
    update_overlay(page, "Clearing search history", 1, 3, extra="Selecting 'All time'")

    def _click_all_time() -> bool:
        try:
            item = page.get_by_role("listitem", name=lambda n: n and "all time" in n.lower()).first
            if item.is_visible(timeout=3000):
                move_and_click(page, item, speed, description="Selecting 'All time'")
                return True
        except Exception:
            pass
        for sel in [
            "li:has-text('All time')",
            "span:has-text('All time')",
            "a:has-text('All time')",
        ]:
            loc = page.locator(sel).first
            try:
                if loc.is_visible(timeout=3000):
                    move_and_click(page, loc, speed, description="Selecting 'All time'")
                    return True
            except Exception:
                continue
        return False

    chose_all = retry_browser_action(_click_all_time)

    rate_limit_sleep(rate_limit_seconds)
    update_overlay(page, "Clearing search history", 2, 3, extra="Confirming deletion")

    def _confirm_delete() -> bool:
        try:
            btn = page.get_by_role("button", name=lambda n: n and ("delete" in n.lower() or "confirm" in n.lower())).first
            if btn.is_visible(timeout=3000):
                move_and_click(page, btn, speed, description="Confirming search history deletion")
                return True
        except Exception:
            pass
        for sel in [
            "button:has-text('Delete')",
            "button:has-text('Confirm')",
        ]:
            loc = page.locator(sel).first
            try:
                if loc.is_visible(timeout=3000):
                    move_and_click(page, loc, speed, description="Confirming search history deletion")
                    return True
            except Exception:
                continue
        return False

    confirmed = retry_browser_action(_confirm_delete)
    if chose_all and confirmed:
        metrics.history_entries_deleted += 1
        narrate_success("Search history cleared")
    else:
        narrate_warning("Could not fully complete search history deletion flow")
        screenshot_on_failure(page, "search_history_confirm")
