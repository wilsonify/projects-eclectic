"""Retry decorators for API and browser actions."""

from __future__ import annotations

import functools
import logging
import random
import time
from typing import Any, Callable, TypeVar

from youtube_cleaner.constants import RETRYABLE_STATUS_CODES

try:
    from googleapiclient.errors import HttpError
except ImportError:
    HttpError = None  # type: ignore[assignment,misc]

T = TypeVar("T")


def retry_api_call(
    max_attempts: int = 5,
    base_delay: float = 1.0,
    retryable_codes: frozenset[int] = RETRYABLE_STATUS_CODES,
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """Decorator: retry on transient *HttpError* with exponential backoff.

    Parameters
    ----------
    max_attempts:
        Total number of tries before giving up.
    base_delay:
        Initial delay in seconds; doubles after each failure.
    retryable_codes:
        HTTP status codes considered transient.
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        if HttpError is None:
            return func  # No Google API — nothing to retry on

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            last_exc: Exception | None = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except HttpError as exc:  # type: ignore[misc]
                    status = exc.resp.status if exc.resp else 0
                    if status not in retryable_codes:
                        raise
                    last_exc = exc
                    delay = base_delay * (2 ** (attempt - 1))
                    logging.warning(
                        "Transient %s on %s (attempt %s/%s). "
                        "Retrying in %.1fs …",
                        status,
                        func.__qualname__,
                        attempt,
                        max_attempts,
                        delay,
                    )
                    time.sleep(delay)
            raise last_exc  # type: ignore[misc]

        return wrapper

    return decorator


def retry_browser_action(
    func: Callable[..., T],
    attempts: int = 3,
    base_delay: float = 0.5,
) -> T:
    """Retry a Playwright interaction with small random delays.

    Parameters
    ----------
    func:
        A zero-argument callable that performs the browser action.
    attempts:
        Maximum number of tries.
    base_delay:
        Base delay between retries; jitter is added automatically.

    Raises
    ------
    Exception
        The original exception after all attempts are exhausted.
    """
    last_exc: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            return func()
        except Exception as exc:
            last_exc = exc
            if attempt < attempts:
                delay = base_delay + random.uniform(0.2, 0.6)
                logging.debug(
                    "Browser action retry %s/%s after %.2fs: %s",
                    attempt,
                    attempts,
                    delay,
                    exc,
                )
                time.sleep(delay)
    raise last_exc  # type: ignore[misc]
