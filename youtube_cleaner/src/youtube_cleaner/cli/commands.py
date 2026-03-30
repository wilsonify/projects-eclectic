"""CLI command handlers for youtube-cleaner.

Each handler orchestrates service calls but contains minimal business logic.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from googleapiclient.errors import HttpError

from youtube_cleaner.analytics.audit import run_audit
from youtube_cleaner.analytics.metrics import export_metrics
from youtube_cleaner.api.client import YouTubeAPIClient
from youtube_cleaner.api.history import clean_history
from youtube_cleaner.api.likes import clean_likes
from youtube_cleaner.api.subscriptions import clean_subscriptions
from youtube_cleaner.browser.recommendations import train_feed
from youtube_cleaner.browser.training import train_positive
from youtube_cleaner.cli.parser import build_parser
from youtube_cleaner.config.loader import load_yaml_config, merge_yaml_config
from youtube_cleaner.models.dataclasses import FeedMetrics
from youtube_cleaner.utils.logging import configure_logging


def main() -> int:
    """Entry point for the youtube-cleaner CLI."""
    parser = build_parser()
    args = parser.parse_args()
    configure_logging(args.verbose)

    # Load optional YAML config and merge.
    cfg = load_yaml_config(Path(args.config))
    merge_yaml_config(args, cfg)

    credentials_file = Path(args.credentials_file)
    token_file = Path(args.token_file)
    user_data_dir = Path(args.user_data_dir)
    user_data_dir.mkdir(parents=True, exist_ok=True)
    csv_path = Path(args.csv) if args.csv else None

    if getattr(args, "channel_handle", ""):
        logging.info("Target profile: %s", args.channel_handle)

    metrics = FeedMetrics()

    try:
        # -- clean-history ------------------------------------------------
        if args.command == "clean-history":
            delete_watch = args.delete_watch
            delete_search = args.delete_search
            if not delete_watch and not delete_search:
                delete_watch = True
                delete_search = True

            clean_history(
                delete_watch=delete_watch,
                delete_search=delete_search,
                assume_yes=args.yes,
                dry_run=args.dry_run,
                headless=args.headless,
                user_data_dir=user_data_dir,
                rate_limit_seconds=args.rate_limit_seconds,
                metrics=metrics,
            )

        # -- clean-subscriptions / clean-likes ----------------------------
        elif args.command in {"clean-subscriptions", "clean-likes"}:
            if not credentials_file.exists():
                logging.error(
                    "Credentials file not found: %s", credentials_file
                )
                return 2

            api = YouTubeAPIClient(
                credentials_file=credentials_file,
                token_file=token_file,
                rate_limit_seconds=args.rate_limit_seconds,
            )
            api.authenticate()

            qt = getattr(args, "quality_threshold", None)

            if args.command == "clean-subscriptions":
                clean_subscriptions(
                    api,
                    keywords=args.keyword,
                    max_subscribers=args.max_subscribers,
                    inactive_days=args.inactive_days,
                    assume_yes=args.yes,
                    dry_run=args.dry_run,
                    metrics=metrics,
                    quality_threshold=qt,
                    csv_path=csv_path,
                    rate_limit_seconds=args.rate_limit_seconds,
                )
            else:
                clean_likes(
                    api,
                    keywords=args.keyword,
                    max_subscribers=args.max_subscribers,
                    inactive_days=args.inactive_days,
                    max_likes_to_scan=args.max_likes_to_scan,
                    assume_yes=args.yes,
                    dry_run=args.dry_run,
                    metrics=metrics,
                    quality_threshold=qt,
                    rate_limit_seconds=args.rate_limit_seconds,
                )

        # -- train-feed ---------------------------------------------------
        elif args.command == "train-feed":
            train_feed(
                max_videos=args.max_videos,
                dont_recommend_channel=args.dont_recommend_channel,
                assume_yes=args.yes,
                dry_run=args.dry_run,
                headless=args.headless,
                user_data_dir=user_data_dir,
                rate_limit_seconds=args.rate_limit_seconds,
                metrics=metrics,
            )

        # -- train-positive -----------------------------------------------
        elif args.command == "train-positive":
            train_positive(
                topics=args.topic,
                max_per_topic=args.max_per_topic,
                assume_yes=args.yes,
                dry_run=args.dry_run,
                headless=args.headless,
                user_data_dir=user_data_dir,
                rate_limit_seconds=args.rate_limit_seconds,
                metrics=metrics,
            )

        # -- audit --------------------------------------------------------
        elif args.command == "audit":
            if not credentials_file.exists():
                logging.error(
                    "Credentials file not found: %s", credentials_file
                )
                return 2

            api = YouTubeAPIClient(
                credentials_file=credentials_file,
                token_file=token_file,
                rate_limit_seconds=args.rate_limit_seconds,
            )
            api.authenticate()

            audit_csv = csv_path or Path("audit.csv")
            run_audit(
                api,
                csv_path=audit_csv,
                keywords=getattr(args, "keyword", None),
                max_subscribers=getattr(args, "max_subscribers", None),
                inactive_days=getattr(args, "inactive_days", None),
                quality_threshold=getattr(args, "quality_threshold", None),
            )

        else:
            parser.print_help()
            return 1

    except KeyboardInterrupt:
        logging.warning("Interrupted by user.")
        return 130
    except HttpError as exc:
        logging.error("YouTube API error: %s", exc)
        return 1
    except Exception as exc:
        logging.exception("Unexpected error: %s", exc)
        return 1
    finally:
        metrics.print_summary()
        export_metrics(metrics)

    return 0
