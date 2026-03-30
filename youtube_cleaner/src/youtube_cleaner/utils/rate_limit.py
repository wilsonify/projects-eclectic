"""Rate limiting helpers with jitter for API and browser actions."""

from __future__ import annotations

import random
import threading
import time

from youtube_cleaner.constants import API_SEMAPHORE_LIMIT

# Global semaphore protecting concurrent playlist API calls.
api_semaphore = threading.BoundedSemaphore(API_SEMAPHORE_LIMIT)


def rate_limit_sleep(seconds: float) -> None:
    """Sleep with added jitter to reduce automation detection.

    Instead of a fixed delay, adds 0.2–0.6 s of random jitter so that
    requests are not perfectly periodic.
    """
    if seconds > 0:
        time.sleep(seconds + random.uniform(0.2, 0.6))
