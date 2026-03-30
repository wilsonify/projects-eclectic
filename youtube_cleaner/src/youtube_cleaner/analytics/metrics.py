"""Feed metrics tracking and JSON export."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from youtube_cleaner.constants import CACHE_DIR, FEED_METRICS_FILE
from youtube_cleaner.models.dataclasses import FeedMetrics


def export_metrics(metrics: FeedMetrics) -> None:
    """Write the current FeedMetrics to ``~/.cache/youtube-cleaner/feed_metrics.json``."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / FEED_METRICS_FILE

    with open(path, "w", encoding="utf-8") as fh:
        json.dump(metrics.model_dump(), fh, indent=2)

    logging.info("Feed metrics exported to %s", path)
