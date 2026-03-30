"""Browser UX helpers — visual cursor movement, highlights, overlays, narration.

Makes automated browser interactions visible and understandable by:
- Animating the mouse cursor to target elements before clicking
- Highlighting elements with a colored border before interacting
- Scrolling smoothly in incremental steps
- Injecting a status overlay into the page showing current progress
- Narrating each action in the CLI with Rich formatting
- Taking a screenshot on failure for debugging
"""

from __future__ import annotations

import datetime as dt
import logging
import math
import time
from typing import Any

from rich.console import Console

from youtube_cleaner.constants import CACHE_DIR

log = logging.getLogger(__name__)
console = Console()

# ── Speed presets ────────────────────────────────────────────────────────

SPEED_PRESETS: dict[str, dict[str, float]] = {
    "slow": {
        "move_duration_ms": 400,
        "pre_click_pause": 0.50,
        "post_click_pause": 0.80,
        "scroll_step_pause": 0.12,
        "highlight_duration_ms": 500,
        "typing_delay_ms": 120,
    },
    "normal": {
        "move_duration_ms": 250,
        "pre_click_pause": 0.30,
        "post_click_pause": 0.50,
        "scroll_step_pause": 0.06,
        "highlight_duration_ms": 300,
        "typing_delay_ms": 60,
    },
    "fast": {
        "move_duration_ms": 100,
        "pre_click_pause": 0.12,
        "post_click_pause": 0.20,
        "scroll_step_pause": 0.02,
        "highlight_duration_ms": 150,
        "typing_delay_ms": 30,
    },
}


def get_speed(speed: str) -> dict[str, float]:
    """Return timing dict for the given speed preset name."""
    return SPEED_PRESETS.get(speed, SPEED_PRESETS["normal"])


# ── Narration ────────────────────────────────────────────────────────────

def narrate(message: str, style: str = "bold cyan") -> None:
    """Print a timestamped narration line to the CLI."""
    ts = dt.datetime.now().strftime("%H:%M:%S")
    console.print(f"  [{style}]{ts}[/{style}]  {message}")


def narrate_step(step: str, detail: str = "") -> None:
    """Print a step indicator: arrow + step name + optional detail."""
    ts = dt.datetime.now().strftime("%H:%M:%S")
    detail_str = f"  [dim]{detail}[/dim]" if detail else ""
    console.print(f"  [dim]{ts}[/dim]  [bold yellow]>[/bold yellow] {step}{detail_str}")


def narrate_success(message: str) -> None:
    """Print a success narration line."""
    ts = dt.datetime.now().strftime("%H:%M:%S")
    console.print(f"  [dim]{ts}[/dim]  [bold green]\u2713[/bold green] {message}")


def narrate_warning(message: str) -> None:
    """Print a warning narration line."""
    ts = dt.datetime.now().strftime("%H:%M:%S")
    console.print(f"  [dim]{ts}[/dim]  [bold yellow]![/bold yellow] {message}")


def narrate_error(message: str) -> None:
    """Print an error narration line."""
    ts = dt.datetime.now().strftime("%H:%M:%S")
    console.print(f"  [dim]{ts}[/dim]  [bold red]\u2717[/bold red] {message}")


# ── Visual cursor movement ──────────────────────────────────────────────

def _get_element_center(page: Any, locator: Any) -> tuple[float, float] | None:
    """Get the center coordinates of a locator's bounding box."""
    try:
        box = locator.bounding_box(timeout=3000)
        if box:
            return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    except Exception:
        pass
    return None


def move_to(page: Any, x: float, y: float, speed: str = "normal") -> None:
    """Animate the mouse cursor to (x, y) in smooth incremental steps."""
    timing = get_speed(speed)
    duration_ms = timing["move_duration_ms"]

    try:
        # Get current mouse position via JS (no Playwright API for this).
        # Fall back to a direct move if we can't determine current pos.
        page.mouse.move(x, y, steps=max(5, int(duration_ms / 20)))
    except Exception:
        log.debug("move_to failed, ignoring")


def move_to_element(page: Any, locator: Any, speed: str = "normal") -> None:
    """Animate the mouse to the center of the given element."""
    center = _get_element_center(page, locator)
    if center:
        move_to(page, center[0], center[1], speed)


# ── Element highlighting ────────────────────────────────────────────────

_HIGHLIGHT_JS = """
(args) => {
    const [selector, durationMs, color] = args;
    let el;
    if (selector.startsWith('__ELEMENT__')) {
        // Use the element directly (passed via locator.evaluate)
        return;
    }
    el = document.querySelector(selector);
    if (!el) return;
    const orig = el.style.outline;
    const origTransition = el.style.transition;
    el.style.transition = 'outline 0.15s ease-in-out';
    el.style.outline = `3px solid ${color}`;
    setTimeout(() => {
        el.style.outline = orig;
        el.style.transition = origTransition;
    }, durationMs);
}
"""

# Simpler version that works on the element itself via locator.evaluate
_HIGHLIGHT_ELEMENT_JS = """
(el, args) => {
    const [durationMs, color] = args;
    const orig = el.style.outline;
    const origTransition = el.style.transition;
    el.style.transition = 'outline 0.15s ease-in-out';
    el.style.outline = `3px solid ${color}`;
    setTimeout(() => {
        el.style.outline = orig;
        el.style.transition = origTransition;
    }, durationMs);
}
"""


def highlight_element(
    page: Any,
    locator: Any,
    speed: str = "normal",
    color: str = "#FF4444",
) -> None:
    """Flash a colored outline around an element to indicate interaction."""
    timing = get_speed(speed)
    duration = int(timing["highlight_duration_ms"])
    try:
        locator.evaluate(_HIGHLIGHT_ELEMENT_JS, [duration, color])
        time.sleep(duration / 1000 * 0.6)  # Wait for most of the flash
    except Exception:
        log.debug("highlight_element failed, continuing")


# ── Combined move + highlight + click ───────────────────────────────────

def move_and_click(
    page: Any,
    locator: Any,
    speed: str = "normal",
    description: str = "",
) -> None:
    """Animate cursor to element, highlight it, pause, then click.

    This is the primary interaction primitive — every visible click should
    go through here so the user watching can follow along.
    """
    timing = get_speed(speed)

    if description:
        narrate_step(description)

    # 1. Scroll into view
    try:
        locator.scroll_into_view_if_needed(timeout=3000)
    except Exception:
        pass

    # 2. Move cursor to element
    move_to_element(page, locator, speed)

    # 3. Highlight
    highlight_element(page, locator, speed)

    # 4. Pre-click pause (human hesitation)
    time.sleep(timing["pre_click_pause"])

    # 5. Click
    locator.click(timeout=5000)

    # 6. Post-click pause (let page react)
    time.sleep(timing["post_click_pause"])


def move_and_hover(
    page: Any,
    locator: Any,
    speed: str = "normal",
    description: str = "",
) -> None:
    """Animate cursor to element, highlight, and hover (no click)."""
    timing = get_speed(speed)

    if description:
        narrate_step(description)

    try:
        locator.scroll_into_view_if_needed(timeout=3000)
    except Exception:
        pass

    move_to_element(page, locator, speed)
    highlight_element(page, locator, speed, color="#44AAFF")

    time.sleep(timing["pre_click_pause"])
    locator.hover(timeout=3000)


# ── Smooth scrolling ────────────────────────────────────────────────────

def smooth_scroll(
    page: Any,
    pixels: int,
    speed: str = "normal",
    description: str = "",
) -> None:
    """Scroll the page in small increments to appear human-like."""
    timing = get_speed(speed)
    step_pause = timing["scroll_step_pause"]

    if description:
        narrate_step(description)

    direction = 1 if pixels > 0 else -1
    remaining = abs(pixels)
    step_size = 150  # pixels per scroll step

    while remaining > 0:
        chunk = min(step_size, remaining)
        try:
            page.mouse.wheel(0, chunk * direction)
        except Exception:
            break
        remaining -= chunk
        if remaining > 0:
            time.sleep(step_pause)


# ── Status overlay ──────────────────────────────────────────────────────

_OVERLAY_JS = """
(args) => {
    const [task, processed, total, extra] = args;
    let overlay = document.getElementById('yt-cleaner-overlay');
    if (!overlay) {
        overlay = document.createElement('div');
        overlay.id = 'yt-cleaner-overlay';
        overlay.style.cssText = `
            position: fixed; top: 12px; right: 12px; z-index: 999999;
            background: rgba(0, 0, 0, 0.85); color: #fff;
            padding: 12px 18px; border-radius: 8px;
            font-family: 'Segoe UI', system-ui, sans-serif;
            font-size: 13px; line-height: 1.5;
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
            pointer-events: none; max-width: 320px;
        `;
        document.body.appendChild(overlay);
    }
    const pct = total > 0 ? Math.round((processed / total) * 100) : 0;
    const bar = total > 0
        ? `<div style="background:#333;border-radius:4px;height:6px;margin:6px 0">` +
          `<div style="background:#4CAF50;height:6px;border-radius:4px;width:${pct}%"></div></div>`
        : '';
    const extraLine = extra ? `<div style="color:#aaa;font-size:11px">${extra}</div>` : '';
    overlay.innerHTML = `
        <div style="font-weight:600;color:#4CAF50">\u25B6 youtube-cleaner</div>
        <div style="margin-top:4px">${task}</div>
        ${bar}
        <div style="color:#ccc">${processed} / ${total}${total > 0 ? ` (${pct}%)` : ''}</div>
        ${extraLine}
    `;
}
"""

_REMOVE_OVERLAY_JS = """
() => {
    const el = document.getElementById('yt-cleaner-overlay');
    if (el) el.remove();
}
"""


def update_overlay(
    page: Any,
    task: str,
    processed: int,
    total: int,
    extra: str = "",
) -> None:
    """Inject or update the in-page status overlay."""
    try:
        page.evaluate(_OVERLAY_JS, [task, processed, total, extra])
    except Exception:
        log.debug("Could not update overlay")


def remove_overlay(page: Any) -> None:
    """Remove the in-page status overlay."""
    try:
        page.evaluate(_REMOVE_OVERLAY_JS)
    except Exception:
        pass


# ── Screenshot on failure ───────────────────────────────────────────────

def screenshot_on_failure(page: Any, context: str = "error") -> str | None:
    """Save a screenshot and return the file path, or None on failure."""
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = CACHE_DIR / f"screenshot_{context}_{ts}.png"
        page.screenshot(path=str(path))
        narrate_warning(f"Screenshot saved: {path}")
        return str(path)
    except Exception:
        log.debug("Could not save screenshot")
        return None


# ── Progress bar helper (CLI-side) ──────────────────────────────────────

def print_progress(current: int, total: int, label: str = "Progress") -> None:
    """Print a simple inline progress indicator."""
    if total <= 0:
        return
    pct = int(current / total * 100)
    bar_len = 25
    filled = int(bar_len * current / total)
    bar = "\u2588" * filled + "\u2591" * (bar_len - filled)
    console.print(
        f"  [dim]{label}[/dim] [{bar}] {current}/{total} ({pct}%)",
        highlight=False,
    )
