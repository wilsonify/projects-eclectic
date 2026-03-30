"""Tests for channel quality scoring."""

from __future__ import annotations

import datetime as dt

from youtube_cleaner.models.dataclasses import ChannelMetadata
from youtube_cleaner.scoring.channel_quality import compute_channel_quality


def test_high_quality_channel() -> None:
    """A popular, actively uploading channel should score high."""
    meta = ChannelMetadata(
        channel_id="UC_high",
        title="Great Channel",
        subscriber_count=600_000,
        video_count=500,
        last_upload_date=dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=5),
    )
    score = compute_channel_quality(meta)
    assert 0.7 <= score <= 1.0, f"Expected high score, got {score}"


def test_dead_channel() -> None:
    """A channel with no subscribers and no recent uploads should score low."""
    meta = ChannelMetadata(
        channel_id="UC_dead",
        title="Dead Channel",
        subscriber_count=100,
        video_count=2,
        last_upload_date=dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=400),
    )
    score = compute_channel_quality(meta)
    assert score <= 0.15, f"Expected low score, got {score}"


def test_unknown_upload_date() -> None:
    """A channel with no known upload date gets a low activity score."""
    meta = ChannelMetadata(
        channel_id="UC_unknown",
        title="Mystery Channel",
        subscriber_count=50_000,
        video_count=10,
        last_upload_date=None,
    )
    score = compute_channel_quality(meta)
    assert 0.0 <= score <= 1.0, f"Score out of range: {score}"


def test_score_is_normalized() -> None:
    """Score must always be between 0.0 and 1.0 regardless of input."""
    for subs in [0, 100, 10_000, 500_000, 10_000_000]:
        for days in [0, 30, 180, 365, 1000]:
            meta = ChannelMetadata(
                channel_id="UC_test",
                subscriber_count=subs,
                video_count=100,
                last_upload_date=(
                    dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
                ),
            )
            score = compute_channel_quality(meta)
            assert 0.0 <= score <= 1.0, f"Score {score} out of range for subs={subs}, days={days}"


def test_score_is_deterministic() -> None:
    """Same input must always produce same score."""
    meta = ChannelMetadata(
        channel_id="UC_det",
        subscriber_count=100_000,
        video_count=200,
        last_upload_date=dt.datetime(2025, 1, 15, tzinfo=dt.timezone.utc),
    )
    scores = {compute_channel_quality(meta) for _ in range(100)}
    assert len(scores) == 1, f"Non-deterministic: got {len(scores)} distinct scores"
