"""Structured logging configuration for youtube-cleaner."""

from __future__ import annotations

import logging


def configure_logging(verbose: bool = False) -> None:
    """Configure timestamped logging for the full script run."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
