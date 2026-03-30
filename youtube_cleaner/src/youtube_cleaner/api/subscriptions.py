"""Subscription management — listing, filtering, and unsubscribing."""

from __future__ import annotations

import csv
import datetime as dt
import logging
from pathlib import Path
from typing import Any

from googleapiclient.errors import HttpError

from youtube_cleaner.api.client import YouTubeAPIClient
from youtube_cleaner.constants import LARGE_DELETION_THRESHOLD
from youtube_cleaner.models.dataclasses import ChannelMetadata, FeedMetrics
from youtube_cleaner.utils.rate_limit import rate_limit_sleep


def _confirm_operation(prompt: str, assume_yes: bool) -> bool:
    """Prompt user before destructive operations unless *--yes* is set."""
    if assume_yes:
        logging.info("Auto-confirm enabled (--yes). Proceeding with: %s", prompt)
        return True
    answer = input(f"{prompt} [y/N]: ").strip().lower()
    return answer in {"y", "yes"}


def _export_channels_csv(
    path: Path,
    channel_rows: list[dict[str, Any]],
) -> None:
    """Write an audit CSV with metadata for post-run review."""
    if not channel_rows:
        return
    fieldnames = [
        "channel_title",
        "subscriber_count",
        "video_count",
        "last_upload_date",
        "quality_score",
        "removed",
    ]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(channel_rows)
    logging.info("Exported %s channel rows to %s", len(channel_rows), path)


# ---------------------------------------------------------------------------
# Filtering
# ---------------------------------------------------------------------------


def _matches_keywords(name: str, keywords: list[str]) -> bool:
    if not keywords:
        return True
    lowered = name.lower()
    return any(kw.lower() in lowered for kw in keywords)


def _is_older_than(
    last_upload: dt.datetime | None, cutoff: dt.datetime | None
) -> bool:
    if cutoff is None:
        return True
    if last_upload is None:
        return True
    return last_upload < cutoff


def filter_channels(
    channels: list[dict[str, Any]],
    channel_metadata: dict[str, ChannelMetadata],
    keywords: list[str],
    max_subscribers: int | None,
    inactive_days: int | None,
    quality_threshold: float | None = None,
) -> list[dict[str, Any]]:
    """Apply keyword / subscriber / activity / quality filters."""
    cutoff = None
    if inactive_days is not None:
        cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=inactive_days)

    selected: list[dict[str, Any]] = []
    for channel in channels:
        cid = channel.get("channel_id")
        if not cid:
            continue

        meta = channel_metadata.get(cid)
        title = meta.title if meta else channel.get("channel_title", "")
        subs = meta.subscriber_count if meta else 0
        last_upload = meta.last_upload_date if meta else None
        qscore = meta.quality_score if meta else None

        if not _matches_keywords(title, keywords):
            continue
        if max_subscribers is not None and subs > max_subscribers:
            continue
        if not _is_older_than(last_upload, cutoff):
            continue
        if quality_threshold is not None and qscore is not None:
            if qscore >= quality_threshold:
                continue

        selected.append(
            {
                **channel,
                "channel_title": title,
                "subscriber_count": subs,
                "last_upload_date": last_upload,
                "quality_score": qscore,
            }
        )

    logging.info("Filtered %s channels matching the cleanup rules.", len(selected))
    return selected


# ---------------------------------------------------------------------------
# Subscription cleanup
# ---------------------------------------------------------------------------


def clean_subscriptions(
    api: YouTubeAPIClient,
    *,
    keywords: list[str],
    max_subscribers: int | None,
    inactive_days: int | None,
    assume_yes: bool,
    dry_run: bool,
    metrics: FeedMetrics,
    quality_threshold: float | None = None,
    csv_path: Path | None = None,
    rate_limit_seconds: float = 1.2,
) -> None:
    """Unsubscribe from channels matching low-quality filters."""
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
    targets = filter_channels(
        channels, metadata, keywords, max_subscribers, inactive_days, quality_threshold
    )

    removed_ids: set[str] = set()
    audit_rows: list[dict[str, Any]] = []

    if not targets:
        logging.info("No subscriptions matched your filters.")
    else:
        # Safety guard for large deletions.
        if len(targets) > LARGE_DELETION_THRESHOLD:
            logging.warning(
                "About to remove %s subscriptions (threshold: %s).",
                len(targets),
                LARGE_DELETION_THRESHOLD,
            )
            if not assume_yes:
                if not _confirm_operation(
                    f"Remove {len(targets)} subscriptions? This exceeds the "
                    f"safety threshold of {LARGE_DELETION_THRESHOLD}.",
                    assume_yes=False,
                ):
                    logging.info("Aborted by user (safety guard).")
                    return

        logging.info("Potential subscriptions to remove:")
        for item in targets:
            logging.info(
                "  - %s | subs=%s | last_upload=%s | quality=%.2f",
                item["channel_title"],
                item["subscriber_count"],
                item["last_upload_date"],
                item.get("quality_score") or 0,
            )

        if _confirm_operation("Proceed with bulk unsubscribe?", assume_yes):
            for target in targets:
                try:
                    if api.unsubscribe(target["subscription_id"], dry_run):
                        metrics.subscriptions_removed += 1
                        removed_ids.add(target.get("channel_id", ""))
                except HttpError as exc:
                    logging.error(
                        "Failed to unsubscribe from %s: %s",
                        target["channel_title"],
                        exc,
                    )
                rate_limit_sleep(rate_limit_seconds)
        else:
            logging.info("Aborted by user.")

    # Build full audit (all channels, not just removed).
    for cid, m in metadata.items():
        audit_rows.append(
            {
                "channel_title": m.title,
                "subscriber_count": m.subscriber_count,
                "video_count": m.video_count,
                "last_upload_date": m.last_upload_date or "",
                "quality_score": m.quality_score,
                "removed": cid in removed_ids,
            }
        )

    if csv_path:
        _export_channels_csv(csv_path, audit_rows)
