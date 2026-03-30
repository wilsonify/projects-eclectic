"""Shared constants for youtube-cleaner."""

from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------------------
# Directories
# ---------------------------------------------------------------------------

# Configuration and session storage.
CONFIG_DIR: Path = Path.home() / ".config" / "youtube-cleaner"

# Cache directory for metadata, seen videos, metrics.
CACHE_DIR: Path = Path.home() / ".cache" / "youtube-cleaner"

# Persistent Playwright browser profile.
BROWSER_DATA_DIR: Path = CACHE_DIR / "playwright-profile"

# Saved browser login session (cookies / local storage).
SESSION_FILE: Path = CONFIG_DIR / "browser-session.json"

# ---------------------------------------------------------------------------
# Cache file names
# ---------------------------------------------------------------------------

CHANNEL_METADATA_CACHE: str = "channel_metadata.json"
SEEN_VIDEOS_CACHE: str = "seen_videos.json"
FEED_METRICS_FILE: str = "feed_metrics.json"

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------

# Rate limit delay between automated browser actions (seconds).
DEFAULT_RATE_LIMIT: float = 1.5

# Maximum videos to process per command run.
DEFAULT_MAX_VIDEOS: int = 40

# Safety guard: warn when removing more than this many subscriptions.
LARGE_DELETION_THRESHOLD: int = 100

# ---------------------------------------------------------------------------
# YouTube URLs
# ---------------------------------------------------------------------------

YOUTUBE_HOME: str = "https://www.youtube.com"
YOUTUBE_HISTORY: str = "https://www.youtube.com/feed/history"
YOUTUBE_SUBSCRIPTIONS: str = "https://www.youtube.com/feed/channels"
GOOGLE_MY_ACTIVITY: str = "https://myactivity.google.com/product/youtube?hl=en"

# ---------------------------------------------------------------------------
# Optional API constants (only used when google-api-python-client is installed)
# ---------------------------------------------------------------------------

SCOPES: list[str] = ["https://www.googleapis.com/auth/youtube"]
YOUTUBE_API_SERVICE_NAME: str = "youtube"
YOUTUBE_API_VERSION: str = "v3"
RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({500, 502, 503, 504})
MAX_METADATA_WORKERS: int = 5
API_SEMAPHORE_LIMIT: int = 3

# ---------------------------------------------------------------------------
# Default speed preset for browser UX
# ---------------------------------------------------------------------------

DEFAULT_SPEED: str = "normal"
VALID_SPEEDS: tuple[str, ...] = ("slow", "normal", "fast")
