"""Persistent file-based caching for channel metadata and seen videos.

Cache directory: ``~/.cache/youtube-cleaner/``
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from youtube_cleaner.constants import (
    CACHE_DIR,
    CHANNEL_METADATA_CACHE,
    SEEN_VIDEOS_CACHE,
)
from youtube_cleaner.models.dataclasses import ChannelMetadata


def _cache_dir() -> Path:
    """Return the cache directory, creating it if necessary."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR


# ---------------------------------------------------------------------------
# Generic JSON load / save
# ---------------------------------------------------------------------------


def load_cache(filename: str) -> dict[str, Any]:
    """Load a JSON cache file.  Returns empty dict when absent or corrupt."""
    path = _cache_dir() / filename
    if not path.exists():
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            return {}
        return data
    except (json.JSONDecodeError, OSError) as exc:
        logging.warning("Could not read cache %s: %s", path, exc)
        return {}


def save_cache(filename: str, data: dict[str, Any]) -> None:
    """Persist *data* as JSON to the cache directory."""
    path = _cache_dir() / filename
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, default=str)
    logging.debug("Saved cache: %s (%s entries)", path, len(data))


# ---------------------------------------------------------------------------
# Channel metadata cache
# ---------------------------------------------------------------------------


def load_channel_cache() -> dict[str, ChannelMetadata]:
    """Load channel metadata cache as typed objects."""
    raw = load_cache(CHANNEL_METADATA_CACHE)
    result: dict[str, ChannelMetadata] = {}
    for cid, entry in raw.items():
        try:
            result[cid] = ChannelMetadata.model_validate(entry)
        except Exception:
            continue
    if result:
        logging.info("Loaded %s channels from metadata cache.", len(result))
    return result


def save_channel_cache(channels: dict[str, ChannelMetadata]) -> None:
    """Persist channel metadata cache."""
    raw = {cid: meta.model_dump(mode="json") for cid, meta in channels.items()}
    save_cache(CHANNEL_METADATA_CACHE, raw)


# ---------------------------------------------------------------------------
# Seen videos cache  (processed recommendation video IDs)
# ---------------------------------------------------------------------------


def load_seen_videos() -> set[str]:
    """Load the set of already-processed video IDs."""
    raw = load_cache(SEEN_VIDEOS_CACHE)
    video_ids = set(raw.get("video_ids", []))
    if video_ids:
        logging.info("Loaded %s seen video IDs from cache.", len(video_ids))
    return video_ids


def save_seen_videos(video_ids: set[str]) -> None:
    """Persist the set of processed video IDs."""
    save_cache(SEEN_VIDEOS_CACHE, {"video_ids": sorted(video_ids)})
