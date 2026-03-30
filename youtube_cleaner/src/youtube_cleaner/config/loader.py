"""YAML configuration loader for youtube-cleaner.

Loads an optional YAML file and merges its values into the argparse
namespace.  CLI flags always override YAML values.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Any

# PyYAML is optional at import time.
try:
    import yaml

    _YAML_AVAILABLE = True
except ImportError:
    _YAML_AVAILABLE = False


def load_yaml_config(path: Path) -> dict[str, Any]:
    """Load an optional YAML config file.  Returns empty dict when absent."""
    if not path.exists():
        return {}
    if not _YAML_AVAILABLE:
        logging.warning(
            "YAML config file found (%s) but PyYAML is not installed. "
            "Install with: pip install pyyaml",
            path,
        )
        return {}
    with open(path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        return {}
    logging.info("Loaded YAML config from %s", path)
    return data


def merge_yaml_config(args: argparse.Namespace, cfg: dict[str, Any]) -> None:
    """Apply YAML config values as defaults — CLI flags always win.

    Handles ``filters``, ``training_topics``, and ``profile`` sections.
    """
    filters = cfg.get("filters", {})

    # Keywords: extend, don't replace.
    yaml_keywords = filters.get("keywords", [])
    if yaml_keywords and not getattr(args, "keyword", None):
        args.keyword = yaml_keywords

    for attr, key in [
        ("max_subscribers", "max_subscribers"),
        ("inactive_days", "inactive_days"),
        ("quality_threshold", "quality_threshold"),
    ]:
        if hasattr(args, attr) and getattr(args, attr) is None:
            yaml_val = filters.get(key)
            if yaml_val is not None:
                setattr(args, attr, yaml_val)

    # Training topics from YAML.
    yaml_topics = cfg.get("training_topics", [])
    if yaml_topics and hasattr(args, "topic") and not args.topic:
        args.topic = yaml_topics

    # Profile identity from YAML.
    profile = cfg.get("profile", {})
    if not getattr(args, "channel_handle", None):
        args.channel_handle = profile.get("channel_handle", "")
    if not getattr(args, "channel_url", None):
        args.channel_url = profile.get("channel_url", "")
