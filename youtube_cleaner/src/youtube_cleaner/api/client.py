"""Central YouTube API client — authentication, service building, helpers.

All paginated list methods include ``@retry_api_call`` so transient server
errors are retried transparently.
"""

from __future__ import annotations

import datetime as dt
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Iterable

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import Resource, build

from youtube_cleaner.cache.storage import load_channel_cache, save_channel_cache
from youtube_cleaner.constants import (
    MAX_METADATA_WORKERS,
    SCOPES,
    YOUTUBE_API_SERVICE_NAME,
    YOUTUBE_API_VERSION,
)
from youtube_cleaner.models.dataclasses import ChannelMetadata
from youtube_cleaner.scoring.channel_quality import compute_channel_quality
from youtube_cleaner.utils.rate_limit import api_semaphore, rate_limit_sleep
from youtube_cleaner.utils.retry import retry_api_call


def _parse_iso_datetime(value: str | None) -> dt.datetime | None:
    """Parse YouTube ISO timestamp strings into timezone-aware datetimes."""
    if not value:
        return None
    if value.endswith("Z"):
        value = value.replace("Z", "+00:00")
    return dt.datetime.fromisoformat(value)


class YouTubeAPIClient:
    """Authentication and low-level API calls for subscriptions, channels,
    and liked videos.

    All paginated list methods include the ``@retry_api_call`` decorator so
    transient server errors are retried transparently.
    """

    def __init__(
        self,
        credentials_file: Path,
        token_file: Path,
        rate_limit_seconds: float,
    ) -> None:
        self.credentials_file = credentials_file
        self.token_file = token_file
        self.rate_limit_seconds = rate_limit_seconds
        self.creds: Credentials | None = None
        self.service: Resource | None = None

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    def authenticate(self) -> None:
        """Authenticate via OAuth and cache the token locally."""
        creds: Credentials | None = None

        if self.token_file.exists():
            creds = Credentials.from_authorized_user_file(
                str(self.token_file), SCOPES
            )

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(self.credentials_file), SCOPES
                )
                creds = flow.run_local_server(port=0)
            self.token_file.write_text(creds.to_json(), encoding="utf-8")

        self.creds = creds
        self.service = build(
            YOUTUBE_API_SERVICE_NAME,
            YOUTUBE_API_VERSION,
            credentials=self.creds,
        )
        logging.info("YouTube API authentication complete.")

    def _service(self) -> Resource:
        if not self.service:
            raise RuntimeError(
                "YouTube service is not initialized. Call authenticate() first."
            )
        return self.service

    # ------------------------------------------------------------------
    # Subscriptions
    # ------------------------------------------------------------------

    @retry_api_call()
    def list_subscriptions(self) -> list[dict[str, Any]]:
        """Return all subscriptions for the authenticated user."""
        service = self._service()
        subscriptions: list[dict[str, Any]] = []
        next_page_token: str | None = None

        while True:
            response = (
                service.subscriptions()
                .list(
                    part="snippet,contentDetails",
                    mine=True,
                    maxResults=50,
                    pageToken=next_page_token,
                )
                .execute()
            )
            subscriptions.extend(response.get("items", []))
            next_page_token = response.get("nextPageToken")
            rate_limit_sleep(self.rate_limit_seconds)
            if not next_page_token:
                break

        logging.info("Fetched %s subscriptions.", len(subscriptions))
        return subscriptions

    # ------------------------------------------------------------------
    # Channel metadata  (with persistent cache + parallel fetching)
    # ------------------------------------------------------------------

    @retry_api_call()
    def get_channel_metadata(
        self, channel_ids: Iterable[str]
    ) -> dict[str, ChannelMetadata]:
        """Fetch title, subscriber count, uploads playlist id per channel.

        Reads from the persistent cache first and only fetches uncached
        channel IDs from the API.  Upload dates are resolved in parallel
        via the uploads playlist.
        """
        service = self._service()
        unique_ids = sorted(set(channel_ids))

        # Load persistent cache.
        cache = load_channel_cache()
        result: dict[str, ChannelMetadata] = {}
        uncached_ids: list[str] = []

        for cid in unique_ids:
            if cid in cache:
                result[cid] = cache[cid]
            else:
                uncached_ids.append(cid)

        if uncached_ids:
            logging.info(
                "Cache hit %s/%s channels; fetching %s from API.",
                len(result),
                len(unique_ids),
                len(uncached_ids),
            )
        else:
            logging.info("All %s channels served from cache.", len(result))

        # Batch-fetch uncached channels in groups of 50.
        for i in range(0, len(uncached_ids), 50):
            chunk = uncached_ids[i : i + 50]
            response = (
                service.channels()
                .list(
                    part="snippet,statistics,contentDetails",
                    id=",".join(chunk),
                    maxResults=50,
                )
                .execute()
            )
            for item in response.get("items", []):
                cid = item["id"]
                uploads_playlist = (
                    item.get("contentDetails", {})
                    .get("relatedPlaylists", {})
                    .get("uploads", "")
                )
                result[cid] = ChannelMetadata(
                    channel_id=cid,
                    title=item.get("snippet", {}).get("title", ""),
                    subscriber_count=int(
                        item.get("statistics", {}).get("subscriberCount", 0)
                    ),
                    video_count=int(
                        item.get("statistics", {}).get("videoCount", 0)
                    ),
                    uploads_playlist_id=uploads_playlist,
                )
            rate_limit_sleep(self.rate_limit_seconds)

        # Resolve upload dates in parallel using a thread pool.
        items_needing_date = [
            (cid, meta.uploads_playlist_id)
            for cid, meta in result.items()
            if meta.uploads_playlist_id and meta.last_upload_date is None
        ]
        if items_needing_date:
            logging.info(
                "Fetching last-upload dates for %s channels (parallel) …",
                len(items_needing_date),
            )
            with ThreadPoolExecutor(max_workers=MAX_METADATA_WORKERS) as pool:
                futures = {
                    pool.submit(self._get_last_upload_date, playlist_id): cid
                    for cid, playlist_id in items_needing_date
                }
                for future in as_completed(futures):
                    cid = futures[future]
                    try:
                        result[cid].last_upload_date = future.result()
                    except Exception as exc:
                        logging.debug(
                            "Could not fetch upload date for %s: %s", cid, exc
                        )

        # Compute quality scores.
        for meta in result.values():
            meta.quality_score = compute_channel_quality(meta)

        # Update persistent cache with newly fetched data.
        save_channel_cache(result)

        return result

    def _get_last_upload_date(self, uploads_playlist_id: str) -> dt.datetime | None:
        """Look up the most recent video in a channel's *uploads* playlist.

        Protected by a semaphore so at most ``API_SEMAPHORE_LIMIT``
        concurrent requests run simultaneously.
        """
        with api_semaphore:
            return self._fetch_last_upload(uploads_playlist_id)

    @retry_api_call()
    def _fetch_last_upload(self, uploads_playlist_id: str) -> dt.datetime | None:
        """Fetch the latest upload date from a playlist (1 quota unit)."""
        service = self._service()
        response = (
            service.playlistItems()
            .list(
                part="snippet",
                playlistId=uploads_playlist_id,
                maxResults=1,
            )
            .execute()
        )
        items = response.get("items", [])
        if not items:
            return None
        published_at = items[0].get("snippet", {}).get("publishedAt")
        rate_limit_sleep(self.rate_limit_seconds)
        return _parse_iso_datetime(published_at)

    # ------------------------------------------------------------------
    # Unsubscribe
    # ------------------------------------------------------------------

    @retry_api_call()
    def unsubscribe(self, subscription_id: str, dry_run: bool) -> bool:
        """Delete a subscription by its resource id."""
        if dry_run:
            logging.info(
                "[DRY-RUN] Would unsubscribe subscription id=%s", subscription_id
            )
            return True
        self._service().subscriptions().delete(id=subscription_id).execute()
        rate_limit_sleep(self.rate_limit_seconds)
        return True

    # ------------------------------------------------------------------
    # Liked videos
    # ------------------------------------------------------------------

    @retry_api_call()
    def list_liked_videos(self, max_items: int = 500) -> list[dict[str, Any]]:
        """Collect liked videos from the authenticated user's likes playlist."""
        service = self._service()
        channel_response = (
            service.channels().list(part="contentDetails", mine=True).execute()
        )
        items = channel_response.get("items", [])
        if not items:
            return []

        likes_playlist_id = (
            items[0]
            .get("contentDetails", {})
            .get("relatedPlaylists", {})
            .get("likes")
        )
        if not likes_playlist_id:
            return []

        liked_videos: list[dict[str, Any]] = []
        next_page_token: str | None = None

        while len(liked_videos) < max_items:
            response = (
                service.playlistItems()
                .list(
                    part="snippet,contentDetails",
                    playlistId=likes_playlist_id,
                    maxResults=50,
                    pageToken=next_page_token,
                )
                .execute()
            )
            for item in response.get("items", []):
                snippet = item.get("snippet", {})
                liked_videos.append(
                    {
                        "video_id": snippet.get("resourceId", {}).get("videoId"),
                        "title": snippet.get("title", ""),
                        "channel_id": (
                            snippet.get("videoOwnerChannelId")
                            or snippet.get("channelId")
                        ),
                        "channel_title": (
                            snippet.get("videoOwnerChannelTitle")
                            or snippet.get("channelTitle")
                        ),
                        "published_at": _parse_iso_datetime(
                            snippet.get("publishedAt")
                        ),
                    }
                )
                if len(liked_videos) >= max_items:
                    break
            next_page_token = response.get("nextPageToken")
            rate_limit_sleep(self.rate_limit_seconds)
            if not next_page_token:
                break

        logging.info("Fetched %s liked videos.", len(liked_videos))
        return liked_videos

    @retry_api_call()
    def remove_like(self, video_id: str, dry_run: bool) -> bool:
        """Set a liked video's rating to *none*."""
        if dry_run:
            logging.info("[DRY-RUN] Would remove like from video id=%s", video_id)
            return True
        self._service().videos().rate(id=video_id, rating="none").execute()
        rate_limit_sleep(self.rate_limit_seconds)
        return True
