"""Watch and search history operations (browser-automation backed)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from youtube_cleaner.browser.driver import (
    ensure_user_logged_in,
    launch_browser,
    role_click,
    safe_click,
)
from youtube_cleaner.models.dataclasses import FeedMetrics
from youtube_cleaner.utils.rate_limit import rate_limit_sleep
from youtube_cleaner.utils.retry import retry_browser_action


def _confirm_operation(prompt: str, assume_yes: bool) -> bool:
    if assume_yes:
        logging.info("Auto-confirm enabled (--yes). Proceeding with: %s", prompt)
        return True
    answer = input(f"{prompt} [y/N]: ").strip().lower()
    return answer in {"y", "yes"}


def clean_history(
    *,
    delete_watch: bool,
    delete_search: bool,
    assume_yes: bool,
    dry_run: bool,
    headless: bool,
    user_data_dir: Path,
    rate_limit_seconds: float,
    metrics: FeedMetrics,
) -> None:
    """Delete watch / search history via browser automation."""
    if not delete_watch and not delete_search:
        logging.info("No history operation requested.")
        return

    if not _confirm_operation("Delete selected history data?", assume_yes):
        logging.info("Aborted by user.")
        return

    browser, page = launch_browser(
        user_data_dir=user_data_dir,
        headless=headless,
    )

    try:
        ensure_user_logged_in(page, rate_limit_seconds)

        if delete_watch:
            _delete_watch_history(page, dry_run, rate_limit_seconds, metrics)

        if delete_search:
            _delete_search_history(page, dry_run, rate_limit_seconds, metrics)
    finally:
        browser.close()


def _delete_watch_history(
    page: Any,
    dry_run: bool,
    rate_limit_seconds: float,
    metrics: FeedMetrics,
) -> None:
    logging.info("Cleaning watch history …")
    if dry_run:
        logging.info("[DRY-RUN] Would delete all watch history.")
        return

    page.goto(
        "https://www.youtube.com/feed/history",
        wait_until="domcontentloaded",
    )
    rate_limit_sleep(rate_limit_seconds)

    clicked = retry_browser_action(
        lambda: role_click(page, "button", "Clear all watch history")
        or safe_click(
            page,
            [
                "yt-formatted-string:has-text('Clear all watch history')",
                "button:has-text('Clear all watch history')",
                "tp-yt-paper-button:has-text('Clear all watch history')",
            ],
        )
    )
    if not clicked:
        logging.warning(
            "Watch history button not found. YouTube UI may have changed."
        )
        return

    confirmed = retry_browser_action(
        lambda: role_click(page, "button", "Clear watch history|Confirm")
        or safe_click(
            page,
            [
                "button:has-text('Clear watch history')",
                "tp-yt-paper-button:has-text('Clear watch history')",
                "button:has-text('Confirm')",
            ],
        )
    )
    if confirmed:
        metrics.history_entries_deleted += 1
        logging.info("Watch history clear request sent.")
    else:
        logging.warning("Watch history confirmation button not found.")


def _delete_search_history(
    page: Any,
    dry_run: bool,
    rate_limit_seconds: float,
    metrics: FeedMetrics,
) -> None:
    logging.info("Cleaning search history …")
    if dry_run:
        logging.info("[DRY-RUN] Would delete all search history.")
        return

    page.goto(
        "https://myactivity.google.com/product/youtube?hl=en",
        wait_until="domcontentloaded",
    )
    rate_limit_sleep(rate_limit_seconds)

    opened = retry_browser_action(
        lambda: role_click(page, "button", "Delete")
        or safe_click(
            page,
            [
                "button:has-text('Delete')",
                "div[role='button']:has-text('Delete')",
            ],
        )
    )
    if not opened:
        logging.warning("Search history delete controls not found.")
        return

    rate_limit_sleep(rate_limit_seconds)

    chose_all = retry_browser_action(
        lambda: role_click(page, "listitem", "All time")
        or safe_click(
            page,
            [
                "li:has-text('All time')",
                "span:has-text('All time')",
                "a:has-text('All time')",
            ],
        )
    )

    rate_limit_sleep(rate_limit_seconds)

    confirmed = retry_browser_action(
        lambda: role_click(page, "button", "Delete|Confirm")
        or safe_click(
            page,
            [
                "button:has-text('Delete')",
                "button:has-text('Confirm')",
            ],
        )
    )
    if chose_all and confirmed:
        metrics.history_entries_deleted += 1
        logging.info("Search history clear request sent.")
    else:
        logging.warning("Could not fully complete search history deletion flow.")
