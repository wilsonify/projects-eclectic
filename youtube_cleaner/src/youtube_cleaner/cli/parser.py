"""Argparse CLI definition for youtube-cleaner."""

from __future__ import annotations

import argparse
import textwrap
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    """Build the argparse CLI with all subcommands."""
    parser = argparse.ArgumentParser(
        description="Clean and reset your YouTube recommendation profile.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent(
            """\
            Examples:
              python -m youtube_cleaner clean-history --delete-watch --delete-search
              python -m youtube_cleaner clean-subscriptions --keyword prank --max-subscribers 200000
              python -m youtube_cleaner clean-likes --keyword clickbait --inactive-days 180
              python -m youtube_cleaner train-feed --max-videos 50 --dont-recommend-channel
              python -m youtube_cleaner train-positive --topic "science lecture" --topic "documentary"
              python -m youtube_cleaner audit --csv audit.csv
            """
        ),
    )

    # -- Global flags --
    parser.add_argument(
        "--config",
        default="youtube-cleaner.yml",
        help="YAML config file (default: youtube-cleaner.yml)",
    )
    parser.add_argument(
        "--credentials-file",
        default="credentials.json",
        help="Google OAuth client file",
    )
    parser.add_argument(
        "--token-file",
        default="youtube_token.json",
        help="Local OAuth token cache",
    )
    parser.add_argument(
        "--user-data-dir",
        default=str(Path.home() / ".cache" / "youtube-cleaner-playwright"),
        help="Playwright persistent browser profile directory",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print actions without executing",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Auto-confirm destructive operations",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run browser in headless mode",
    )
    parser.add_argument(
        "--rate-limit-seconds",
        type=float,
        default=1.2,
        help="Delay between automated actions (default: 1.2)",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logs")
    parser.add_argument(
        "--csv",
        default=None,
        help="Path to export channels_audit.csv (subscription/likes/audit commands)",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # clean-history -------------------------------------------------------
    hist = subparsers.add_parser("clean-history", help="Delete watch/search history")
    hist.add_argument(
        "--delete-watch", action="store_true", help="Delete all watch history"
    )
    hist.add_argument(
        "--delete-search", action="store_true", help="Delete all search history"
    )

    # clean-subscriptions -------------------------------------------------
    subs = subparsers.add_parser(
        "clean-subscriptions", help="Unsubscribe from filtered channels"
    )
    subs.add_argument(
        "--keyword",
        action="append",
        default=[],
        help="Keyword filter for channel names (repeatable)",
    )
    subs.add_argument(
        "--max-subscribers",
        type=int,
        default=None,
        help="Only target channels with subscribers <= this number",
    )
    subs.add_argument(
        "--inactive-days",
        type=int,
        default=None,
        help="Only target channels with last upload older than N days",
    )
    subs.add_argument(
        "--quality-threshold",
        type=float,
        default=None,
        help="Remove channels with quality score below this (0.0–1.0)",
    )

    # clean-likes ---------------------------------------------------------
    likes = subparsers.add_parser(
        "clean-likes",
        help="Remove likes from videos posted by filtered channels",
    )
    likes.add_argument(
        "--keyword", action="append", default=[], help="Keyword filter"
    )
    likes.add_argument(
        "--max-subscribers", type=int, default=None, help="Subscriber threshold"
    )
    likes.add_argument(
        "--inactive-days",
        type=int,
        default=None,
        help="Channel inactivity threshold",
    )
    likes.add_argument(
        "--quality-threshold",
        type=float,
        default=None,
        help="Remove likes from channels below this quality score",
    )
    likes.add_argument(
        "--max-likes-to-scan",
        type=int,
        default=500,
        help="Maximum liked videos to inspect",
    )

    # train-feed ----------------------------------------------------------
    train = subparsers.add_parser(
        "train-feed", help="Mark recommendations as not interested"
    )
    train.add_argument(
        "--max-videos", type=int, default=40, help="Max videos to process"
    )
    train.add_argument(
        "--dont-recommend-channel",
        action="store_true",
        help="Also click Don't recommend channel",
    )

    # train-positive ------------------------------------------------------
    pos = subparsers.add_parser(
        "train-positive",
        help="Watch & like curated topics to improve recommendations",
    )
    pos.add_argument(
        "--topic",
        action="append",
        default=[],
        help="Search query topic (repeatable)",
    )
    pos.add_argument(
        "--max-per-topic",
        type=int,
        default=3,
        help="Videos to watch per topic (default: 3)",
    )

    # audit ---------------------------------------------------------------
    audit = subparsers.add_parser(
        "audit",
        help="Export subscription audit CSV (read-only, no destructive actions)",
    )
    audit.add_argument(
        "--keyword",
        action="append",
        default=[],
        help="Keyword filter for would-remove calculation",
    )
    audit.add_argument(
        "--max-subscribers", type=int, default=None, help="Subscriber threshold"
    )
    audit.add_argument(
        "--inactive-days", type=int, default=None, help="Inactivity threshold"
    )
    audit.add_argument(
        "--quality-threshold",
        type=float,
        default=None,
        help="Quality score threshold for would-remove",
    )

    return parser
