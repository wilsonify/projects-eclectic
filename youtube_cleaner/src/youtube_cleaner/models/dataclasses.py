"""Shared data models for youtube-cleaner using Pydantic."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field


class ChannelMetadata(BaseModel):
    """Metadata for a single YouTube channel."""

    channel_id: str
    title: str = ""
    subscriber_count: int = 0
    video_count: int = 0
    uploads_playlist_id: str = ""
    last_upload_date: dt.datetime | None = None
    quality_score: float = 0.0


class FeedMetrics(BaseModel):
    """Aggregated counters for a single script run."""

    subscriptions_removed: int = 0
    likes_removed: int = 0
    recommendations_hidden: int = 0
    positive_signals: int = 0
    history_entries_deleted: int = 0


class AppConfig(BaseModel):
    """Application configuration loaded from YAML or defaults."""

    rate_limit_seconds: float = 1.5
    headless: bool = False
    max_videos: int = 40
    max_per_topic: int = 3

    keywords: list[str] = Field(default_factory=list)
    max_subscribers: int | None = None
    inactive_days: int | None = None
    quality_threshold: float | None = None

    training_topics: list[str] = Field(default_factory=list)

    channel_handle: str = ""
    channel_url: str = ""
    speed: str = "normal"
