"""Analytics — audit reports and feed metrics for youtube-cleaner."""

from youtube_cleaner.analytics.metrics import export_metrics

__all__ = ["export_metrics", "run_audit"]


def __getattr__(name: str) -> object:
    if name == "run_audit":
        from youtube_cleaner.analytics.audit import run_audit

        return run_audit
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
