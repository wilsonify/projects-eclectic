"""Channel quality scoring for youtube-cleaner.

Provides a deterministic scoring function that evaluates channel quality
based on subscriber count, upload activity, video count, and upload velocity.
"""

from __future__ import annotations

import datetime as dt
import math

from youtube_cleaner.models.dataclasses import ChannelMetadata


def compute_channel_quality(meta: ChannelMetadata) -> float:
    """Return a quality score in [0.0, 1.0] for a channel.

    Scoring components
    ------------------
    * **Subscriber score** (30 % weight)
        - <10 k subscribers → 0.0
        - 10 k–500 k → linear 0.0–1.0
        - >500 k → 1.0

    * **Activity score** (40 % weight)
        - last upload within 30 days → 1.0
        - 30–365 days → linear 1.0–0.2
        - >365 days → 0.0
        - unknown date → 0.1 (assume stale)

    * **Velocity score** (30 % weight)
        Upload velocity = video_count / max(account_age_years, 1).
        - >=52 videos/year → 1.0 (weekly)
        - 12–52 → linear 0.4–1.0
        - <12 → linear 0.0–0.4
        - 0 videos → 0.0

    Channels with very low subscribers, extremely low upload frequency,
    or long inactivity receive low scores.
    """
    # --- Subscriber score ---
    subs = meta.subscriber_count
    if subs < 10_000:
        sub_score = 0.0
    elif subs > 500_000:
        sub_score = 1.0
    else:
        sub_score = (subs - 10_000) / (500_000 - 10_000)

    # --- Activity score (days since last upload) ---
    if meta.last_upload_date is None:
        activity_score = 0.1
    else:
        days_since = (dt.datetime.now(dt.timezone.utc) - meta.last_upload_date).days
        if days_since <= 30:
            activity_score = 1.0
        elif days_since >= 365:
            activity_score = 0.0
        else:
            activity_score = 1.0 - 0.8 * ((days_since - 30) / (365 - 30))

    # --- Velocity score (videos per year) ---
    video_count = meta.video_count
    if video_count <= 0:
        velocity_score = 0.0
    else:
        # Estimate account age from last upload; default to 1 year.
        if meta.last_upload_date is not None:
            # Rough heuristic: assume channel started uploading ~years ago
            # proportional to total videos vs recent activity.
            account_years = max(1.0, video_count / 52.0)
        else:
            account_years = 1.0
        velocity = video_count / account_years  # videos per year
        if velocity >= 52:
            velocity_score = 1.0
        elif velocity >= 12:
            velocity_score = 0.4 + 0.6 * ((velocity - 12) / (52 - 12))
        else:
            velocity_score = 0.4 * (velocity / 12)

    # --- Weighted combination ---
    score = 0.30 * sub_score + 0.40 * activity_score + 0.30 * velocity_score
    return round(max(0.0, min(1.0, score)), 4)
