"""YouTube Data API integration for youtube-cleaner (optional extras)."""

__all__ = ["YouTubeAPIClient"]


def __getattr__(name: str) -> object:
    if name == "YouTubeAPIClient":
        from youtube_cleaner.api.client import YouTubeAPIClient

        return YouTubeAPIClient
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
