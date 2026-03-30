"""Allow execution via ``python -m youtube_cleaner``."""

from youtube_cleaner.cli.app import app_main

raise SystemExit(app_main())
