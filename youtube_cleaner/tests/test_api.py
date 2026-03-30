"""Tests for API client initialization and helpers."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from unittest import mock

import pytest

try:
    from youtube_cleaner.api.client import YouTubeAPIClient, _parse_iso_datetime
    _API_AVAILABLE = True
except ImportError:
    _API_AVAILABLE = False

pytestmark = pytest.mark.skipif(not _API_AVAILABLE, reason="google API extras not installed")


def test_parse_iso_datetime_utc() -> None:
    """Standard YouTube ISO timestamp with Z suffix."""
    result = _parse_iso_datetime("2025-06-15T10:30:00Z")
    assert result is not None
    assert result.year == 2025
    assert result.month == 6
    assert result.day == 15


def test_parse_iso_datetime_none() -> None:
    """None input returns None."""
    assert _parse_iso_datetime(None) is None


def test_parse_iso_datetime_empty() -> None:
    """Empty string returns None."""
    assert _parse_iso_datetime("") is None


def test_client_requires_authentication() -> None:
    """Calling _service() before authenticate() raises RuntimeError."""
    client = YouTubeAPIClient(
        credentials_file=Path("fake_creds.json"),
        token_file=Path("fake_token.json"),
        rate_limit_seconds=0.0,
    )
    try:
        client._service()
        assert False, "Expected RuntimeError"
    except RuntimeError as exc:
        assert "authenticate" in str(exc).lower()
