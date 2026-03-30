"""Browser session management — login persistence and state storage.

Manages the saved browser authentication state so users only need to
log in once.  Uses a persistent browser profile at
``~/.cache/youtube-cleaner/playwright-profile`` so Google does not block
the sign-in as an automated browser.
"""

from __future__ import annotations

import logging
from pathlib import Path

from rich.console import Console

from youtube_cleaner.constants import BROWSER_DATA_DIR, CONFIG_DIR, SESSION_FILE, YOUTUBE_HOME

console = Console()
log = logging.getLogger(__name__)

# Chromium flags that make the automated browser look like a normal install.
_BROWSER_ARGS: list[str] = [
    "--disable-blink-features=AutomationControlled",
    "--no-first-run",
    "--no-default-browser-check",
]


def session_exists() -> bool:
    """Return True if a saved browser session file exists."""
    return SESSION_FILE.exists()


def delete_session() -> None:
    """Remove the saved browser session file."""
    if SESSION_FILE.exists():
        SESSION_FILE.unlink()
        console.print("[yellow]Browser session deleted.[/yellow]")
    else:
        console.print("[dim]No saved session to delete.[/dim]")


def create_login_session(headless: bool = False) -> None:
    """Launch a visible browser, let the user log in, and save the state.

    Uses ``launch_persistent_context`` with a real user-data directory so
    Google does not flag the browser as automated.

    Steps:
    1. Launch persistent Chromium (visible so user can interact)
    2. Navigate to YouTube
    3. Wait for manual login
    4. Save browser storage state to SESSION_FILE
    """
    from playwright.sync_api import sync_playwright

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    BROWSER_DATA_DIR.mkdir(parents=True, exist_ok=True)

    console.print("\n[bold]Launching browser for YouTube login…[/bold]")
    console.print("Log in to your Google account in the browser window.")
    console.print("Press [bold green]Enter[/bold green] here when you are logged in.\n")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_DATA_DIR),
            headless=headless,
            args=_BROWSER_ARGS,
            locale="en-US",
            ignore_default_args=["--enable-automation"],
        )

        page = context.pages[0] if context.pages else context.new_page()
        page.goto(YOUTUBE_HOME, wait_until="domcontentloaded")

        # Wait for manual login.
        input()

        # Save the full storage state (cookies + localStorage).
        context.storage_state(path=str(SESSION_FILE))
        console.print("[bold green]✓[/bold green] Session saved to %s" % SESSION_FILE)

        context.close()


def load_session_context(playwright_instance: object, headless: bool = False) -> tuple:
    """Create a persistent browser context with the saved session.

    Returns (context, context, page) — the first element is the context
    (which acts as both browser and context for persistent contexts).
    The caller should call ``context.close()`` when done.
    """
    from playwright.sync_api import Playwright

    p: Playwright = playwright_instance  # type: ignore[assignment]
    BROWSER_DATA_DIR.mkdir(parents=True, exist_ok=True)

    kwargs: dict = {
        "user_data_dir": str(BROWSER_DATA_DIR),
        "headless": headless,
        "args": _BROWSER_ARGS,
        "locale": "en-US",
        "ignore_default_args": ["--enable-automation"],
    }

    context = p.chromium.launch_persistent_context(**kwargs)
    page = context.pages[0] if context.pages else context.new_page()

    # Return (context, context, page) to maintain the 3-tuple interface.
    # With persistent contexts, there is no separate browser object.
    return context, context, page


def save_context_state(context: object) -> None:
    """Persist the current browser context state to SESSION_FILE.

    Silently ignores errors if the context is already closed.
    """
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        context.storage_state(path=str(SESSION_FILE))  # type: ignore[union-attr]
        log.debug("Session state saved.")
    except Exception:
        log.debug("Could not save session state (context may be closed).")
