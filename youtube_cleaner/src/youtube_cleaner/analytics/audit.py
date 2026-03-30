"""Audit report generation — CSV export of channel scores without changes."""

from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Any

from youtube_cleaner.api.client import YouTubeAPIClient
from youtube_cleaner.models.dataclasses import ChannelMetadata


def run_audit(
    api: YouTubeAPIClient,
    *,
    csv_path: Path,
    keywords: list[str] | None = None,
    max_subscribers: int | None = None,
    inactive_days: int | None = None,
    quality_threshold: float | None = None,
) -> None:
    """Fetch subscriptions, compute quality scores, and export audit CSV.

    This command performs **no destructive actions**.

    CSV fields: channel_title, subscriber_count, video_count,
    last_upload_date, quality_score, would_remove.
    """
    import datetime as dt

    raw_subs = api.list_subscriptions()
    channels = [
        {
            "subscription_id": item["id"],
            "channel_id": (
                item.get("snippet", {}).get("resourceId", {}).get("channelId")
            ),
            "channel_title": item.get("snippet", {}).get("title", ""),
        }
        for item in raw_subs
    ]

    metadata = api.get_channel_metadata(
        ch["channel_id"] for ch in channels if ch.get("channel_id")
    )

    # Determine which channels *would* be removed under current filters.
    cutoff = None
    if inactive_days is not None:
        cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=inactive_days)

    fieldnames = [
        "channel_title",
        "subscriber_count",
        "video_count",
        "last_upload_date",
        "quality_score",
        "would_remove",
    ]
    rows: list[dict[str, Any]] = []

    for ch in channels:
        cid = ch.get("channel_id")
        if not cid:
            continue
        meta = metadata.get(cid)
        if meta is None:
            continue

        would_remove = _would_remove(
            meta,
            keywords=keywords or [],
            max_subscribers=max_subscribers,
            cutoff=cutoff,
            quality_threshold=quality_threshold,
        )

        rows.append(
            {
                "channel_title": meta.title,
                "subscriber_count": meta.subscriber_count,
                "video_count": meta.video_count,
                "last_upload_date": (
                    meta.last_upload_date.isoformat() if meta.last_upload_date else ""
                ),
                "quality_score": meta.quality_score,
                "would_remove": would_remove,
            }
        )

    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    logging.info("Audit complete: %s channels exported to %s", len(rows), csv_path)


def _would_remove(
    meta: ChannelMetadata,
    *,
    keywords: list[str],
    max_subscribers: int | None,
    cutoff: "dt.datetime | None",
    quality_threshold: float | None,
) -> bool:
    """Check if a channel would be removed under the given filter criteria."""
    import datetime as dt

    if keywords:
        lowered = meta.title.lower()
        if not any(kw.lower() in lowered for kw in keywords):
            return False
    if max_subscribers is not None and meta.subscriber_count > max_subscribers:
        return False
    if cutoff is not None:
        if meta.last_upload_date is not None and meta.last_upload_date >= cutoff:
            return False
    if quality_threshold is not None and meta.quality_score >= quality_threshold:
        return False
    return True
