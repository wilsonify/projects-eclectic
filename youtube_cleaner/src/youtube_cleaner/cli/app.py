"""Typer CLI for youtube-cleaner — browser-first YouTube profile toolkit.

Commands:
  setup          Log in to YouTube and save session
  clean-feed     Dismiss homepage recommendations
  clean-history  Delete watch / search history
  train-feed     Watch & like curated topics
  audit          Export subscription audit CSV (requires API extras)
  reset-session  Delete saved browser session
"""

from __future__ import annotations

import logging
import subprocess
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from youtube_cleaner.browser.session import (
    create_login_session,
    delete_session,
    session_exists,
)
from youtube_cleaner.config.loader import load_yaml_config
from youtube_cleaner.constants import DEFAULT_MAX_VIDEOS, DEFAULT_RATE_LIMIT, DEFAULT_SPEED, VALID_SPEEDS
from youtube_cleaner.models.dataclasses import AppConfig, FeedMetrics
from youtube_cleaner.utils.logging import configure_logging

app = typer.Typer(
    name="youtube-cleaner",
    help="Clean and retrain your YouTube recommendation profile.",
    add_completion=False,
    no_args_is_help=True,
)

console = Console()
log = logging.getLogger(__name__)


def _load_config(config_path: str) -> AppConfig:
    """Load YAML config and return an AppConfig instance."""
    raw = load_yaml_config(Path(config_path))
    if not raw:
        return AppConfig()

    filters = raw.get("filters", {})
    profile = raw.get("profile", {})
    return AppConfig(
        keywords=filters.get("keywords", []),
        max_subscribers=filters.get("max_subscribers"),
        inactive_days=filters.get("inactive_days"),
        quality_threshold=filters.get("quality_threshold"),
        training_topics=raw.get("training_topics", []),
        channel_handle=profile.get("channel_handle", ""),
        channel_url=profile.get("channel_url", ""),
    )


def _ensure_playwright_browsers() -> None:
    """Install Playwright Chromium if not already present."""
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            p.chromium.launch(headless=True).close()
    except Exception:
        console.print("[yellow]Installing Playwright Chromium browser…[/yellow]")
        subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            check=True,
        )


def _print_metrics(metrics: FeedMetrics) -> None:
    """Print a summary of what was done."""
    parts: list[str] = []
    if metrics.subscriptions_removed:
        parts.append(f"subscriptions removed: {metrics.subscriptions_removed}")
    if metrics.likes_removed:
        parts.append(f"likes removed: {metrics.likes_removed}")
    if metrics.recommendations_hidden:
        parts.append(f"recommendations hidden: {metrics.recommendations_hidden}")
    if metrics.positive_signals:
        parts.append(f"positive signals: {metrics.positive_signals}")
    if metrics.history_entries_deleted:
        parts.append(f"history entries deleted: {metrics.history_entries_deleted}")
    if parts:
        console.print(f"\n[bold green]Done:[/bold green] {', '.join(parts)}")
    else:
        console.print("\n[dim]No changes made.[/dim]")


# ── setup ────────────────────────────────────────────────────────────────

@app.command()
def setup(
    headless: bool = typer.Option(False, help="Run browser in headless mode"),
) -> None:
    """Log in to YouTube and save the browser session.

    A Chromium window will open — log in to your Google account, then
    press Enter in the terminal.  The session is saved so you don't need
    to repeat this.
    """
    configure_logging(verbose=False)
    _ensure_playwright_browsers()
    create_login_session(headless=headless)
    console.print("[bold green]✓[/bold green] Setup complete. You can now run commands.")


# ── clean-feed ───────────────────────────────────────────────────────────

@app.command("clean-feed")
def clean_feed(
    max_videos: int = typer.Option(DEFAULT_MAX_VIDEOS, help="Max videos to dismiss"),
    dont_recommend_channel: bool = typer.Option(
        False, "--dont-recommend-channel", help="Also block the channel"
    ),
    yes: bool = typer.Option(False, "--yes", "-y", help="Auto-confirm"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview without changes"),
    headless: bool = typer.Option(False, help="Headless browser"),
    rate_limit: float = typer.Option(DEFAULT_RATE_LIMIT, help="Delay between actions (s)"),
    speed: str = typer.Option(DEFAULT_SPEED, help="Interaction speed: slow/normal/fast"),
    config: str = typer.Option("youtube-cleaner.yml", help="YAML config file"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Debug logging"),
) -> None:
    """Dismiss homepage recommendations as 'Not interested'."""
    configure_logging(verbose)
    if speed not in VALID_SPEEDS:
        console.print(f"[red]Invalid speed '{speed}'. Choose from: {', '.join(VALID_SPEEDS)}[/red]")
        raise typer.Exit(1)
    cfg = _load_config(config)
    metrics = FeedMetrics()

    from youtube_cleaner.browser.recommendations import train_feed

    train_feed(
        max_videos=max_videos,
        dont_recommend_channel=dont_recommend_channel,
        assume_yes=yes,
        dry_run=dry_run,
        headless=headless,
        rate_limit_seconds=rate_limit,
        metrics=metrics,
        speed=speed,
    )
    _print_metrics(metrics)


# ── clean-history ────────────────────────────────────────────────────────

@app.command("clean-history")
def clean_history_cmd(
    delete_watch: bool = typer.Option(True, help="Delete watch history"),
    delete_search: bool = typer.Option(True, help="Delete search history"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Auto-confirm"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview without changes"),
    headless: bool = typer.Option(False, help="Headless browser"),
    rate_limit: float = typer.Option(DEFAULT_RATE_LIMIT, help="Delay between actions (s)"),
    speed: str = typer.Option(DEFAULT_SPEED, help="Interaction speed: slow/normal/fast"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Debug logging"),
) -> None:
    """Delete YouTube watch and/or search history."""
    configure_logging(verbose)
    if speed not in VALID_SPEEDS:
        console.print(f"[red]Invalid speed '{speed}'. Choose from: {', '.join(VALID_SPEEDS)}[/red]")
        raise typer.Exit(1)
    metrics = FeedMetrics()

    from youtube_cleaner.browser.history import clean_history

    clean_history(
        delete_watch=delete_watch,
        delete_search=delete_search,
        assume_yes=yes,
        dry_run=dry_run,
        headless=headless,
        rate_limit_seconds=rate_limit,
        metrics=metrics,
        speed=speed,
    )
    _print_metrics(metrics)


# ── train-feed ───────────────────────────────────────────────────────────

@app.command("train-feed")
def train_feed_cmd(
    topic: Optional[list[str]] = typer.Option(None, "--topic", "-t", help="Topics (repeatable)"),
    max_per_topic: int = typer.Option(3, help="Videos per topic"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Auto-confirm"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview without changes"),
    headless: bool = typer.Option(False, help="Headless browser"),
    rate_limit: float = typer.Option(DEFAULT_RATE_LIMIT, help="Delay between actions (s)"),
    speed: str = typer.Option(DEFAULT_SPEED, help="Interaction speed: slow/normal/fast"),
    config: str = typer.Option("youtube-cleaner.yml", help="YAML config file"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Debug logging"),
) -> None:
    """Watch and like curated topics to improve recommendations."""
    configure_logging(verbose)
    if speed not in VALID_SPEEDS:
        console.print(f"[red]Invalid speed '{speed}'. Choose from: {', '.join(VALID_SPEEDS)}[/red]")
        raise typer.Exit(1)
    cfg = _load_config(config)
    metrics = FeedMetrics()

    topics = list(topic) if topic else cfg.training_topics
    if not topics:
        console.print("[yellow]No topics provided. Use --topic or add training_topics to config.[/yellow]")
        raise typer.Exit(1)

    from youtube_cleaner.browser.training import train_positive

    train_positive(
        topics=topics,
        max_per_topic=max_per_topic,
        assume_yes=yes,
        dry_run=dry_run,
        headless=headless,
        rate_limit_seconds=rate_limit,
        metrics=metrics,
        speed=speed,
    )
    _print_metrics(metrics)


# ── audit ────────────────────────────────────────────────────────────────

@app.command()
def audit(
    csv: str = typer.Option("audit.csv", help="Output CSV path"),
    credentials_file: str = typer.Option("credentials.json", help="Google OAuth credentials"),
    token_file: str = typer.Option("youtube_token.json", help="OAuth token cache"),
    rate_limit: float = typer.Option(DEFAULT_RATE_LIMIT, help="API rate limit (s)"),
    config: str = typer.Option("youtube-cleaner.yml", help="YAML config file"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Debug logging"),
) -> None:
    """Export subscription audit CSV (requires google API extras).

    Install API support: pip install 'youtube-cleaner[api]'
    """
    configure_logging(verbose)
    cfg = _load_config(config)

    try:
        from youtube_cleaner.api.client import YouTubeAPIClient
    except ImportError:
        console.print(
            "[red]API extras not installed.[/red] Run: "
            "[bold]pip install 'youtube-cleaner\\[api]'[/bold]"
        )
        raise typer.Exit(2)

    creds = Path(credentials_file)
    if not creds.exists():
        console.print(f"[red]Credentials file not found:[/red] {creds}")
        raise typer.Exit(2)

    from youtube_cleaner.analytics.audit import run_audit

    api = YouTubeAPIClient(
        credentials_file=creds,
        token_file=Path(token_file),
        rate_limit_seconds=rate_limit,
    )
    api.authenticate()

    run_audit(
        api,
        csv_path=Path(csv),
        keywords=cfg.keywords or None,
        max_subscribers=cfg.max_subscribers,
        inactive_days=cfg.inactive_days,
        quality_threshold=cfg.quality_threshold,
    )
    console.print(f"[bold green]✓[/bold green] Audit exported to [bold]{csv}[/bold]")


# ── reset-session ────────────────────────────────────────────────────────

@app.command("reset-session")
def reset_session() -> None:
    """Delete the saved browser session."""
    delete_session()


# ── entry point ──────────────────────────────────────────────────────────

def app_main() -> None:
    """Entry point called by ``pyproject.toml`` console script."""
    app()
