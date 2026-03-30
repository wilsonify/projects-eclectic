"""Liked video management — listing and removing likes."""

from __future__ import annotations

import logging
from typing import Any

from googleapiclient.errors import HttpError

from youtube_cleaner.api.client import YouTubeAPIClient
from youtube_cleaner.api.subscriptions import filter_channels
from youtube_cleaner.models.dataclasses import FeedMetrics
from youtube_cleaner.utils.rate_limit import rate_limit_sleep


def _confirm_operation(prompt: str, assume_yes: bool) -> bool:
    if assume_yes:
        logging.info("Auto-confirm enabled (--yes). Proceeding with: %s", prompt)
        return True
    answer = input(f"{prompt} [y/N]: ").strip().lower()
    return answer in {"y", "yes"}


def clean_likes(
    api: YouTubeAPIClient,
    *,
    keywords: list[str],
    max_subscribers: int | None,
    inactive_days: int | None,
    max_likes_to_scan: int,
    assume_yes: bool,
    dry_run: bool,
    metrics: FeedMetrics,
    quality_threshold: float | None = None,
    rate_limit_seconds: float = 1.2,
) -> None:
    """Remove likes from videos posted by low-quality channels."""
    liked_videos = api.list_liked_videos(max_items=max_likes_to_scan)
    if not liked_videos:
        logging.info("No liked videos available.")
        return

    metadata = api.get_channel_metadata(
        v["channel_id"] for v in liked_videos if v.get("channel_id")
    )
    candidate_channels = [
        {
            "channel_id": v.get("channel_id"),
            "channel_title": v.get("channel_title", ""),
        }
        for v in liked_videos
        if v.get("channel_id")
    ]

    low_q = filter_channels(
        candidate_channels,
        metadata,
        keywords,
        max_subscribers,
        inactive_days,
        quality_threshold,
    )
    low_q_ids = {ch["channel_id"] for ch in low_q}

    targets = [v for v in liked_videos if v.get("channel_id") in low_q_ids]
    if not targets:
        logging.info("No liked videos matched your low-quality filters.")
        return

    logging.info("Found %s liked videos from filtered channels.", len(targets))
    if not _confirm_operation(
        "Proceed with removing likes from these videos?", assume_yes
    ):
        logging.info("Aborted by user.")
        return

    for item in targets:
        vid = item.get("video_id")
        if not vid:
            continue
        try:
            if api.remove_like(vid, dry_run):
                metrics.likes_removed += 1
        except HttpError as exc:
            logging.error(
                "Failed removing like for '%s': %s", item.get("title"), exc
            )
        rate_limit_sleep(rate_limit_seconds)
