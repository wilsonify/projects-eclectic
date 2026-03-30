"""Tests for persistent cache storage."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from unittest import mock

from youtube_cleaner.cache.storage import (
    load_cache,
    load_seen_videos,
    save_cache,
    save_seen_videos,
)


def test_load_missing_cache() -> None:
    """Loading a nonexistent cache file returns empty dict."""
    with mock.patch(
        "youtube_cleaner.cache.storage._cache_dir",
        return_value=Path(tempfile.mkdtemp()),
    ):
        result = load_cache("nonexistent.json")
        assert result == {}


def test_save_and_load_cache() -> None:
    """Round-trip: save then load should return the same data."""
    tmp = Path(tempfile.mkdtemp())
    with mock.patch("youtube_cleaner.cache.storage._cache_dir", return_value=tmp):
        data = {"key1": "value1", "key2": 42}
        save_cache("test.json", data)
        loaded = load_cache("test.json")
        assert loaded == data


def test_seen_videos_round_trip() -> None:
    """Save and load seen video IDs."""
    tmp = Path(tempfile.mkdtemp())
    with mock.patch("youtube_cleaner.cache.storage._cache_dir", return_value=tmp):
        ids = {"video_abc", "video_xyz", "video_123"}
        save_seen_videos(ids)
        loaded = load_seen_videos()
        assert loaded == ids


def test_load_corrupt_cache() -> None:
    """A corrupt JSON file should return empty dict, not crash."""
    tmp = Path(tempfile.mkdtemp())
    (tmp / "bad.json").write_text("{invalid json", encoding="utf-8")
    with mock.patch("youtube_cleaner.cache.storage._cache_dir", return_value=tmp):
        result = load_cache("bad.json")
        assert result == {}
