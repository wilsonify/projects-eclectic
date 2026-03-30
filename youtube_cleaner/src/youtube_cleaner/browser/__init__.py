"""Playwright browser automation for youtube-cleaner."""

from youtube_cleaner.browser.driver import role_click, safe_click
from youtube_cleaner.browser.session import (
    create_login_session,
    delete_session,
    load_session_context,
    save_context_state,
    session_exists,
)
from youtube_cleaner.browser.ux import (
    highlight_element,
    move_and_click,
    move_and_hover,
    narrate,
    narrate_step,
    narrate_success,
    narrate_warning,
    screenshot_on_failure,
    smooth_scroll,
    update_overlay,
)

__all__ = [
    "create_login_session",
    "delete_session",
    "highlight_element",
    "load_session_context",
    "move_and_click",
    "move_and_hover",
    "narrate",
    "narrate_step",
    "narrate_success",
    "narrate_warning",
    "role_click",
    "safe_click",
    "save_context_state",
    "screenshot_on_failure",
    "session_exists",
    "smooth_scroll",
    "update_overlay",
]
